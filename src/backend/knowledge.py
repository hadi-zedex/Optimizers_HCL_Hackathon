"""Masked source ingestion, ticket classification, hybrid search, and evidence checks."""
import csv
import hashlib
import re
from collections import Counter
from datetime import datetime, timezone

from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from .contract import ROOT, timestamp, uid

DATA = ROOT / "data" / "it_ticket_dataset_v1"
SEED_INDEX = "corpus-v1"
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I)
PHONE = re.compile(r"(?<![\w-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?![\w-])")
CODE = re.compile(r"\b[a-z]{2,8}(?:-[a-z]{2,10})?-\d{2,5}\b", re.I)


def mask(text, name=None):
    if name:
        text = re.sub(r"\b" + re.escape(name) + r"\b", "[name]", text, flags=re.I)
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text))


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def rows():
    history = csv_rows(DATA / "historical_tickets.csv")
    historical_ids = {row["ticket_id"] for row in history}
    answers = ROOT / "data" / "it_ticket_evaluation_v1" / "answer_key.csv"
    labels = {row["ticket_id"]: row["label_reviewed"] for row in csv_rows(answers)
              if row["set"] == "historical" and row["ticket_id"] in historical_ids}
    if labels.keys() != historical_ids:
        raise ValueError("Reviewed labels must cover every historical ticket.")
    sources = {}
    training = []
    for row in history:
        def field(name):
            return mask(row[name], row["reporter_name"]) if row[name] else None

        key = row["ticket_id"]
        label = labels[key]
        source = dict(
            source_id=key, source_type="historical_ticket", title=field("title"),
            status=row["status"].lower(), application=field("application"),
            applicable_versions=[field("app_version")] if field("app_version") else [],
            environment=field("environment"), service=field("service"),
            assignment_group=field("assignment_group"), category=label.split(" / ", 1)[0],
            source_version="1", created_at=timestamp(row["created_at"]).isoformat(),
            description=field("description"), procedure=field("resolution_notes"),
            prerequisites=[], access_level=row["access_level"],
        )
        sources[key] = source
        training.append((ticket_text(source), label))
    for row in csv_rows(DATA / "knowledge_articles.csv"):
        if row["status"] != "approved":
            continue
        key = row["article_id"]
        prerequisites = [mask(row["prerequisites"])] if row["prerequisites"] else []
        sources[key] = dict(
            source_id=key, source_type="knowledge_article", title=mask(row["title"]),
            status="approved", application=mask(row["application"]),
            applicable_versions=row["applicable_versions"].split(","),
            environment="Production" if "Production environment" in row["prerequisites"] else None,
            service=None, assignment_group=mask(row["owner"]), category=row["category"],
            source_version=row["version"], created_at=datetime.fromisoformat(row["approved_on"]).replace(
                tzinfo=timezone.utc).isoformat(),
            description=None, procedure=mask(row["steps"]), prerequisites=prerequisites,
            access_level=row["access_level"],
        )
    return sources, training


def ticket_text(record):
    fields = ("title", "description", "exact_error", "application", "environment", "service")
    return " ".join(filter(None, [*(record.get(k) for k in fields), *record.get("symptoms", [])]))


def source_text(record):
    return "\n".join(filter(None, [ticket_text(record), *record["prerequisites"], record["procedure"]]))


def tokens(text):
    return re.findall(r"[\w-]+", text.casefold())


class Knowledge:
    def __init__(self, store, mode="tfidf", revision=None):
        if mode not in ("tfidf", "bge"):
            raise ValueError("RETRIEVAL_MODE must be tfidf or bge.")
        self.store = store
        self.mode = mode
        self.revision = revision
        self.index = None
        self.index_version = None
        self.model = None

    @property
    def embedding_version(self):
        return f"BAAI/bge-small-en-v1.5@{self.revision or 'main'}" if self.mode == "bge" else "local-tfidf-v1"

    def initialize(self):
        sources, training = rows()
        texts, labels = zip(*training)
        self.features = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.classifier = LogisticRegression(max_iter=1000, random_state=0)
        self.classifier.fit(self.features.fit_transform(texts), labels)
        with self.store.transaction(write=True) as db:
            if not db.get("meta", "active"):
                for source_id, source in sources.items():
                    db.put("seed", source_id, source)
                db.put("snapshot", SEED_INDEX, {})
                db.put("meta", "active", SEED_INDEX)

    def classify(self, ticket):
        probabilities = self.classifier.predict_proba(self.features.transform([ticket_text(ticket)]))[0]
        choice = probabilities.argmax()
        category, subcategory = self.classifier.classes_[choice].split(" / ", 1)
        impact, urgency = ticket["impact"], ticket["urgency"]
        levels = {"high": 0, "medium": 1, "low": 2}
        missing = [name for name in ("impact", "urgency") if not ticket[name]]
        priority = "unknown" if missing else f"P{min(4, 1 + levels[impact] + levels[urgency])}"
        return dict(category=category, subcategory=subcategory, model_score=float(probabilities[choice]),
                    priority=priority, priority_review_required=bool(missing),
                    priority_reason=f"Missing {', '.join(missing)}." if missing else None)

    def load_index(self, version, sources):
        if version != self.index_version:
            eligible = {s["source_id"]: s for s in sources if s["status"] in ("resolved", "approved")}
            self.index = Retrieval(eligible, self)
            self.index_version = version
        return self.index

    def dense_collection(self, sources):
        import chromadb
        from sentence_transformers import SentenceTransformer

        if self.model is None:
            self.model = SentenceTransformer("BAAI/bge-small-en-v1.5", revision=self.revision, device="cpu")
            self.chroma = chromadb.EphemeralClient()
            self.collection = None
        documents = {}
        parent = {}
        for source_id, source in sources.items():
            for part, passage in enumerate(self.passages(source)):
                key = f"{source_id}#{part}"
                documents[key] = passage
                parent[key] = source_id
        cache_keys = {key: hashlib.sha256(f"{self.embedding_version}\n{doc}".encode()).hexdigest()
                      for key, doc in documents.items()}
        with self.store.transaction() as db:
            cache = {item["hash"]: item["vector"] for item in db.all("embedding")}
        missing = {cache_keys[key]: doc for key, doc in documents.items() if cache_keys[key] not in cache}
        if missing:
            vectors = self.model.encode(list(missing.values()), normalize_embeddings=True, batch_size=16)
            with self.store.transaction(write=True) as db:
                for key, vector in zip(missing, vectors.tolist()):
                    db.put("embedding", key, {"hash": key, "vector": vector})
                    cache[key] = vector
        collection = self.chroma.create_collection(uid("ticket-evidence"), embedding_function=None)
        try:
            ids = list(documents)
            for start in range(0, len(ids), 200):
                batch = ids[start:start + 200]
                collection.add(ids=batch, embeddings=[cache[cache_keys[key]] for key in batch],
                               metadatas=[{"source_id": parent[key]} for key in batch])
        except Exception:
            self.chroma.delete_collection(collection.name)
            raise
        if self.collection is not None:
            self.chroma.delete_collection(self.collection.name)
        self.collection = collection
        return collection, parent

    def passages(self, source):
        text = source_text(source)
        tokenizer = self.model.tokenizer
        limit = self.model.max_seq_length - tokenizer.num_special_tokens_to_add()
        if len(tokenizer.encode(text, add_special_tokens=False)) <= limit:
            return [text]
        passages = []
        for section in text.splitlines():
            ids = tokenizer.encode(section, add_special_tokens=False, verbose=False)
            passages.extend(tokenizer.decode(ids[start:start + limit]) for start in range(0, len(ids), limit))
        return passages


class Retrieval:
    def __init__(self, sources, knowledge):
        self.sources = sources
        self.ids = list(sources)
        self.knowledge = knowledge
        documents = [source_text(source) for source in sources.values()]
        self.keyword = BM25Okapi([tokens(text) for text in documents])
        if knowledge.mode == "bge":
            self.collection, self.parents = knowledge.dense_collection(sources)
        else:
            self.tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
            self.matrix = self.tfidf.fit_transform(documents)

    def search(self, ticket):
        text = ticket_text(ticket)
        keyword = self.ranks(self.keyword.get_scores(tokens(text)))
        if self.knowledge.mode == "bge":
            query = self.knowledge.model.encode(
                "Represent this sentence for searching relevant passages: " + text,
                normalize_embeddings=True,
            ).tolist()
            count = min(50, len(self.parents))
            hits = self.collection.query(query_embeddings=[query], n_results=count)["ids"][0]
            ids = list(dict.fromkeys(self.parents[hit] for hit in hits))[:10]
            vector = {source_id: i for i, source_id in enumerate(ids, 1)}
        else:
            scores = (self.matrix @ self.tfidf.transform([text]).T).toarray().ravel()
            vector = self.ranks(scores)

        def fused(source_id):
            return sum(1 / (60 + ranking[source_id]) for ranking in (vector, keyword) if source_id in ranking)

        ids = sorted(vector.keys() | keyword.keys(), key=lambda key: (-fused(key), key))
        return [dict(source_id=key, source_version=self.sources[key]["source_version"],
                     vector_rank=vector.get(key), keyword_rank=keyword.get(key), fused_rank=i,
                     selected=False) for i, key in enumerate(ids, 1)]

    def ranks(self, scores):
        sorted_ids = sorted(zip(self.ids, scores), key=lambda row: (-row[1], row[0]))
        return {key: i for i, (key, score) in enumerate(sorted_ids[:10], 1) if score > 0}


def codes(text):
    return set(CODE.findall(text.upper()))


def instruction(source):
    procedure = source["procedure"] or ""
    if source["source_type"] == "knowledge_article":
        return re.sub(r"^\s*1\.\s*", "", procedure.split("\n", 1)[0]).strip()
    if source["source_type"] == "reviewed_ticket":
        return procedure.splitlines()[0] if procedure else ""
    match = re.search(r"\bAction:\s*(.+?)(?:\.\s*Verification|$)", procedure, re.I | re.S)
    if match:
        return match.group(1).strip()
    # These resolved notes mark the action separately from the verification.
    match = re.match(r"(?:done:\s*([^;]+);\s*checked:|Desk:\s*([^\n]+)\nRequester:)", procedure, re.I)
    if match:
        return next(group.strip() for group in match.groups() if group)
    return ""


def observations(text):
    """Recognize specific symptom and context combinations from reviewed source notes."""
    text = text.casefold()
    result = codes(text)
    if re.search(r"(?:old|previous) (?:office|corporate) (?:profile|link|connection)", text):
        result.add("old-vpn-profile")
    if (re.search(r"(?:new handset|previous phone was replaced|new phone|replacement.device)", text)
            and re.search(r"sign.in|approval", text)
            and re.search(r"not receiving|isn't receiving|nothing arrives|doesn't come through", text)):
        result.add("replacement-phone-no-approval")
    return result


def source_observations(source):
    return observations(" ".join([source.get("title", ""), source["description"] or "", *source["prerequisites"]]))


def gate(ticket, ranked_sources):
    """Require matching diagnostic codes and explicit compatible context for demo recommendations."""
    diagnostic = observations(ticket_text(ticket))
    matches = []
    ambiguous = bool(len(diagnostic) > 1)
    for source in ranked_sources:
        source_codes = source_observations(source)
        if not diagnostic & source_codes or not instruction(source):
            continue
        context = ((ticket["application"], [source["application"]]),
                   (ticket["app_version"], source["applicable_versions"]),
                   (ticket["environment"], [source["environment"]]))
        if any(value and allowed and value.casefold() not in allowed for value, allowed in
               ((value, [item.casefold() for item in options if item]) for value, options in context)):
            continue
        if any(not value or not any(options) for value, options in context):
            ambiguous = True
            continue
        matches.append(source)
    if ambiguous and (matches or len(diagnostic) <= 1):
        return "AMBIGUOUS", []
    if len({instruction(source).casefold().rstrip(".") for source in matches}) > 1:
        return "CONFLICT", []
    if ambiguous:
        return "AMBIGUOUS", []
    return (None, matches[:3]) if matches else ("NO_EVIDENCE", [])
