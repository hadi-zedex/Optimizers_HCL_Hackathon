import argparse
import csv
import hashlib
import json
import random
import re
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 20261210
IST = timezone(timedelta(hours=5, minutes=30))
HIST_START = datetime(2025, 12, 1, tzinfo=IST)
CUTOFF = datetime(2026, 12, 1, tzinfo=IST)
DAYS = (CUTOFF - HIST_START).days
APPS = {
    "F": ("Finance App", "5.1", "5.2", "Finance Support", "Business Applications"),
    "V": ("VPN Client", "3.8", "4.0", "Network", "Network Operations"),
    "M": ("Mail Client", "16.4", "16.6", "Email", "Messaging Support"),
    "I": ("Identity Portal", "2.3", "2.4", "Identity", "Identity Support"),
}
LABELS = {
    "K": ("Access and Identity", "Account locked"),
    "P": ("Access and Identity", "Password reset"),
    "M": ("Access and Identity", "Multi-factor prompt"),
    "C": ("Application Failure", "Crash on launch"),
    "L": ("Application Failure", "Login error after update"),
    "S": ("Application Failure", "Slow performance"),
    "E": ("Configuration", "Email profile"),
    "R": ("Configuration", "Printer setup"),
    "V": ("Configuration", "VPN profile"),
    "N": ("Network", "VPN connectivity"),
    "W": ("Network", "Wi-Fi drop"),
}
NEIGHBORS = {"K":"P", "P":"K", "M":"K", "C":"L", "L":"C", "S":"C",
             "E":"L", "R":"E", "V":"N", "N":"V", "W":"N"}
PRIORITY = {
    "high":{"high":"P1","medium":"P2","low":"P3"},
    "medium":{"high":"P2","medium":"P3","low":"P4"},
    "low":{"high":"P3","medium":"P4","low":"P4"},
}
STATUS_COUNTS = {"Resolved":1840, "Escalated":230, "Unresolved":115, "Reopened":115}
STYLE_TARGET = {"clear":20,"shorthand":30,"copied_chat":15,"minimal":15,"vague":10,"pasted_detail":10}
MIX = {
    "historical":{"duplicate":1800,"ordinary":300,"hard_negative":60,"ambiguous":60,"restricted":80},
    "tuning":{"duplicate":50,"hard_negative":15,"ambiguous":10,"restricted":5,"ordinary":20},
    "evaluation":{"duplicate":100,"hard_negative":30,"ambiguous":20,"restricted":10,"ordinary":40},
    "demo":{"strong":4,"weak":2,"no_evidence":2,"restricted":1,"ambiguous":1},
}
TICKET_FIELDS = ("ticket_id created_at first_response_at resolved_at status reopened_count title "
                 "description symptoms category subcategory impact urgency priority "
                 "reporter_requested_priority intent application app_version environment service "
                 "assignment_group reporter_department reporter_name location resolution_status "
                 "resolution_notes actions_tried access_level").split()
KEY_FIELDS = ("ticket_id article_id cluster_id root_cause_code is_hard_negative is_ambiguous "
              "fix_valid_for_versions label_original label_reviewed label_changed set scenario_type "
              "resolution_note_style lookalike_ticket_id eligible_source_ids expected_decision "
              "expected_escalation_reason run_access").split()
ARTICLE_FIELDS = ("article_id title steps prerequisites category subcategory application "
                  "applicable_versions owner version approved_on review_date status access_level "
                  "related_clusters").split()

DEPT = {
    "F":["Finance","Operations","Sales","HR"],
    "V":["Operations","Engineering","Finance","Customer Support","Sales","HR"],
    "M":["Customer Support","Sales","Operations","HR","Finance","Engineering"],
    "I":["HR","Engineering","Operations","Customer Support","Finance","Sales"],
}
FIRST = "Anika Devika Isha Kavya Leena Meera Naina Priya Rhea Sana Tara Veena Aarav Adil Arjun Dev Farhan Kabir Kiran Naveen Nikhil Rahul Rehan Rishi Samir Varun".split()
LAST = "Balan Bose Chand Das Dutt Iyer Jain Joseph Kapoor Kurian Menon Nair Naqvi Pillai Rao Sen Shah Singh Thomas Varma".split()
PLACES = ["HQ","Regional Office West","Operations Annex","Home office","Distribution Centre"]
WORK = {
    "Finance":["approve the payment batch","send the month-end figures","finish reconciliation","post the expense claims"],
    "Operations":["hand over to the next shift","update the dispatch board","finish the stock count","check the order backlog"],
    "Sales":["send the quote","join the customer call","update the account notes","pull the weekly pipeline"],
    "HR":["finish onboarding","review the leave requests","prepare the people report","finish the roster update"],
    "Engineering":["review the release","check the build handoff","start the test run","open the team dashboard"],
    "Customer Support":["reply to a customer","hand over the queue","check the case history","prepare the daily service update"],
}
TRIED = {
    "F":["Closed and reopened the application","Tried the same step in a fresh window","Asked a colleague to try with their own account","Retried from the approved app shortcut"],
    "V":["Disconnected and tried once more","Checked if normal web pages load","Restarted the VPN Client","Asked another remote user if they could connect"],
    "M":["Closed and reopened Mail Client","Checked whether web mail opens","Retried after restarting the client","Checked the same folder in another approved view"],
    "I":["Retried in a fresh managed browser window","Opened the portal from the company home page","Checked which account was selected","Asked a colleague if the portal opens"],
}
CHECKS = {
    "F":"Ask the reporter which Finance App screen is affected and capture the exact displayed error.",
    "V":"Confirm whether normal internet access works and capture the VPN client error.",
    "M":"Capture the operation that fails and check whether web mail is affected.",
    "I":"Record where sign-in stops and capture the on-screen message without requesting any secret.",
}

@dataclass(frozen=True)
class Case:
    nr: str
    app: str
    versions: str
    label: str
    pair: str
    title: str
    symptom: str
    clue: str
    cause: str
    fix: str
    verify: str
    cluster: str
    env: str = "Production"
    access: str = "public"
    weak: bool = False

    @property
    def valid_versions(self):
        _, older, newer, _, _ = APPS[self.app]
        return {"a": [older], "b": [newer], "*": [older,newer]}[self.versions]

def setup(source):
    cases = []
    for ix, line in enumerate((source / "recurring_cases.psv").read_text(encoding="utf-8").splitlines(), 1):
        app, ver, label, pair, title, symptom, clue, cause, fix, verify = line.split("|")
        cases.append(Case(f"RC-{app}-{ix:02}", app, ver, label, pair, title, symptom, clue,
                          cause, fix, verify, f"CL-{ix:03}",
                          env="Test" if ix == 12 else "Production", weak=ix in (15,45)))
    ordinary = [line.split("|") for line in (source / "ordinary_cases.psv").read_text(encoding="utf-8").splitlines()]
    scopes = json.loads((source / "scopes.json").read_text(encoding="utf-8"))
    wording = {case.nr: tuple(line.split("|")) for case,line in zip(cases, (source / "paraphrases.psv").read_text(encoding="utf-8").splitlines(), strict=True)}
    return cases, ordinary, scopes, wording

def scoped(template, item, code, access="public", cluster=""):
    app, label, title, symptom, cause, fix, verify = template
    expand = lambda text: text.format(item=item)
    return Case(code, app, "*", label, "", title, expand(symptom),
                f"The affected item is {item}", expand(cause), expand(fix), expand(verify),
                cluster, access=access)

def priority(impact, urgency):
    return PRIORITY[impact][urgency] if impact and urgency else "unknown"

def timestamp(value):
    return value.isoformat(timespec="seconds") if value else ""

def business_time(rng, base, offset):
    hour = rng.choices([7,8,9,10,11,12,13,14,15,16,17,18,21], [2,5,13,15,11,7,8,10,10,8,6,3,2])[0]
    return base + timedelta(days=offset,hours=hour,minutes=rng.randrange(60))

def contextual_text(rng, case, department, variant, kind):
    tried = rng.choice(TRIED[case.app]) if rng.random() < .47 and kind != "ambiguous" else ""
    work = rng.choice(WORK[department])
    app = APPS[case.app][0]
    if kind == "ambiguous":
        prompts = {
            "F":["finance app not working since morning", "can't get into finance, pls help", "finance screen just stays there"],
            "V":["vpn not working from home", "stuck connecting today, anyone around?", "no access since this morning"],
            "M":["mail not working again", "mail stuck pls call", "can't use inbox on laptop"],
            "I":["portal sign in not working", "can't get the approval thing", "account issue, call when free"],
        }[case.app]
        title = rng.choice(prompts)
        excerpt = title if title.endswith(("?", "!", ".")) else f"{title}."
        body = rng.choice([f"{excerpt} Need to {work}.", f"{excerpt} Works for someone else maybe.",
                           f"{excerpt} Worked yesterday. Can someone take a look?", title])
        return title, body, "", tried
    sample_title = case.title if kind == "hard_negative" or rng.random() < .43 else case.symptom
    if not case.pair and "The affected item is " in case.clue and rng.random() < .6:
        sample_title = f"{sample_title} - {case.clue.removeprefix('The affected item is ')}"
    if variant in (0, 5, 10):
        body = f"{case.symptom.lower()}. {case.clue}. need to {work}."
    elif variant in (1, 6, 11):
        body = f"Morning. {case.symptom}. {case.clue}. Could someone check this before I {work}?"
    elif variant in (2, 7, 12):
        body = f"Caller reports: {case.symptom}. Detail noted on the call: {case.clue}."
    elif variant in (3, 8, 13):
        body = f"{case.symptom}.\n\nWhat I can see: {case.clue}.\nApp: {app}."
    else:
        body = f"Having trouble while trying to {work}. {case.symptom}. {case.clue}."
    if tried:
        body += f" {tried}; same issue."
    if rng.random() < .09:
        body += rng.choice([" Please pick this up; I still have work queued.",
                            " Can we take a look today?", " This is holding up my work again."])
    detail = "" if rng.random() < .18 else case.symptom
    return sample_title, body, detail, tried

def note_text(rng, case, status, style, version):
    if status in ("Escalated", "Unresolved"):
        return {
            "clear": f"Issue still open. {CHECKS[case.app]} No fix verified.",
            "shorthand": "still failing, awaiting user or next team",
            "copied_chat": "Desk: Can you confirm what you see now?\nRequester: Still happening.",
            "minimal": "pending",
            "vague": rng.choice(["", "pending update"]),
            "pasted_detail": f"Reported detail: {case.clue}. Pending investigation.",
        }[style]
    if style == "vague":
        return rng.choice(["", "ticket closed", "user replied", "marked done", "see previous conversation"])
    action = case.fix
    verify = case.verify
    note = {
        "clear": f"Resolution recorded for {APPS[case.app][0]} {version}. Action: {action}. Verification passed: {verify}.",
        "shorthand": f"done: {action[0].lower() + action[1:]}; checked: {verify[0].lower() + verify[1:]}.",
        "copied_chat": f"Desk: {action}.\nRequester: Tested again; working.\nDesk check: {verify}.",
        "minimal": f"{action}. User confirmed.",
        "pasted_detail": f"Observed: {case.clue}. Action taken: {action}. Confirmed: {verify}.",
    }[style]
    if status == "Reopened":
        note += " Initial check passed. The requester later reported that the symptom returned."
    return note

def write_csv(path, fields, items):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(items)

def zip_folder(path, folder):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for entry in sorted(folder.iterdir()):
            item = zipfile.ZipInfo(entry.name, date_time=(2026,12,10,0,0,0))
            item.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(item, entry.read_bytes(), compresslevel=9)

def generate(source, output):
    rng = random.Random(SEED)
    cases, templates, scopes, wording = setup(source)
    tables = {}
    keys = []
    cases_by_id = {}
    departments_by_app = {app: [(name, department) for name, department in sorted(EMPLOYEES.items()) if department in departments] for app, departments in DEPT.items()}
    historical = []
    cluster_counts = [27, 33, 25, 35, 29, 31, 24, 36, 28, 32] * 6
    for ix, (case, count) in enumerate(zip(cases, cluster_counts), 1):
        historical.extend((case,"duplicate",ix,j) for j in range(count))
    scoped_history = []
    seq = 0
    for template in templates:
        for item in scopes[template[0]].split(","):
            seq += 1
            ordinary = scoped(template,item,f"RC-LOCAL-{seq:03}")
            scoped_history.append(ordinary)
            historical.append((ordinary,"ordinary",seq,0))
    paired = [c for c in cases if not c.pair.endswith("8")]
    historical += [(c,"hard_negative",0,j) for j,c in enumerate(paired + paired[:4])]
    for j in range(60):
        c = cases[j]
        # Ambiguous entries still have a reviewed category for reporting, with the cause withheld.
        historical.append((replace(c, nr="", cluster=""),"ambiguous",0,j))
    private_items = [
        "Treasury approval console","Payroll review console","Board reporting workspace",
        "Finance audit workbook","Payroll remote access","HR consultation suite",
        "Board correspondence mailbox","Internal investigations portal",
    ]
    template_indices = [1,2,3,4,5,7,10,19]
    staff_groups = [
        "Finance Support","Finance Support","Identity Support","Identity Support",
        "Network Operations","Network Operations","Messaging Support","Identity Support",
    ]
    private_cases = [scoped(templates[t], item, f"RC-PRIVATE-{i:02}", "restricted", f"SEC-{i:03}")
                     for i,(t,item) in enumerate(zip(template_indices,private_items),1)]
    for c in private_cases:
        historical.extend((c,"restricted",0,j) for j in range(10))

    # Prioritize resolved, detailed examples as anchors for each legitimate cluster.
    locked = {}
    for ix, entry in enumerate(historical):
        c, kind, _, j = entry
        if (kind in ("duplicate","restricted") and j == 0) or kind == "hard_negative":
            locked[ix] = "Resolved"
    remaining = [status for status,n in STATUS_COUNTS.items()
                 for _ in range(n - Counter(locked.values())[status])]
    rng.shuffle(remaining)
    states = [locked[i] if i in locked else remaining.pop() for i in range(len(historical))]
    vague_ids = {i for i, (case, _, _, _) in enumerate(historical) if case.weak}
    style_lock = {i:"vague" for i in vague_ids}
    style_lock.update({i:"clear" for i in locked if i not in vague_ids})
    # Spread the fixed allocations across the target proportions rather than overusing clear anchors.
    clear_indices = [i for i in style_lock if style_lock[i] == "clear"]
    for i, ix in enumerate(clear_indices):
        style_lock[ix] = ("clear","shorthand","copied_chat")[i%3]
    error_code = re.compile(r"\b(?:FIN|VPN|MAIL|ID)(?:-[A-Z]+)+-\d+\b")
    paste_pool = [i for i, (case, _, _, _) in enumerate(historical)
                  if i not in style_lock and error_code.search(case.clue)]
    for i in rng.sample(paste_pool, 230):
        style_lock[i] = "pasted_detail"
    style_bag = [name for name,pct in STYLE_TARGET.items()
                 for _ in range(23*pct - Counter(style_lock.values())[name])]
    rng.shuffle(style_bag)
    styles = [style_lock[i] if i in style_lock else style_bag.pop() for i in range(len(historical))]
    assert not style_bag and not remaining

    history_by_cluster = defaultdict(list)
    history_by_pair = defaultdict(list)
    seen_text = set()

    def add(split, case, kind, created, status, style, variant, version=None):
        next_id = 1 + sum(len(x) for x in tables.values())
        ticket_id = f"TCK-{next_id:06}"
        if version is None:
            version = rng.choice(case.valid_versions)
        app_name, older, newer, service, group = APPS[case.app]
        reporter, dept = rng.choice(departments_by_app[case.app])
        if case.access == "restricted":
            choices = {"F":["Finance"],"V":["Finance","HR"],"M":["HR","Finance"],"I":["HR"]}[case.app]
            dept = rng.choice(choices)
            reporter = rng.choice([name for name, value in employees if value == dept])
        intake_case = replace(case, symptom=wording[case.nr][0], clue=wording[case.nr][1]) if case.nr in wording and (split != "historical" or variant % 5 == 4) else case
        title, body, symptoms, tried = contextual_text(rng, intake_case, dept, variant % 15, kind)
        attempts = 0
        while (title,body) in seen_text and attempts < 100:
            title, body, symptoms, tried = contextual_text(rng, intake_case, dept, rng.randrange(15), kind)
            attempts += 1
        if (title,body) in seen_text:
            received = created.strftime("%H:%M on %d %b")
            body += f" Desk intake recorded at {received}."
            if (title,body) in seen_text:
                body += f" Follow-up reference {ticket_id}."
        seen_text.add((title,body))
        approved_example = split == "evaluation" and kind == "duplicate" and case.nr == "RC-F-01" and variant == 0
        if kind == "ambiguous":
            impact, urgency = rng.choice([("",""),("","high"),("low","")])
        else:
            impact = rng.choices(["low","medium","high"],[72,24,4])[0]
            shared_scope = {"CL-007","CL-008","CL-017","CL-023","CL-027","CL-028","CL-037"}
            if case.cluster not in shared_scope:
                impact = "low"
            elif impact == "high" and case.cluster not in {"CL-017","CL-027"}:
                impact = "medium"
            if (split == "evaluation" and kind == "duplicate" and case.cluster == "CL-027") or (
                split == "historical" and case.cluster == "CL-017" and variant == 0
            ):
                impact = "high"
            if impact == "high":
                body += (" Dispatch says staff across three offices are affected during shift handover."
                         if case.cluster == "CL-017" else
                         " The sales lead says remote teams in three offices cannot open CRM.")
            elif impact == "medium":
                body += " A few people on our team are seeing the same issue."
            urgency = rng.choices(["low","medium","high"],[18,55,27])[0]
            if impact == "high":
                urgency = "high"
        if approved_example:
            title = "finance app keeps sending me back to login"
            body = ("Updated to 5.2 this morning. Password goes through, then it dumps me back at sign-in. "
                    "Saw FIN-SESSION-12 once. Restarted twice. My teammate can still get in. "
                    "Can you make this P1? I need to approve invoices before noon?")
            tried = "Restarted twice"
            dept = "Finance"
            reporter = rng.choice([name for name, value in employees if value == dept])
            impact, urgency = "low", "high"
        computed = priority(impact,urgency)
        reported = rng.choice(["P1","P2"]) if rng.random() < .14 else (computed if rng.random() < .25 and computed != "unknown" else "")
        if approved_example:
            reported = "P1"
        response = resolved = None
        if split == "historical":
            wait = {"P1": (4,24), "P2": (9,96), "P3": (18,360), "P4": (28,1260), "unknown": (18,480)}
            lo, hi = wait[computed]
            response = created + timedelta(minutes=rng.randint(lo,hi))
            if response >= CUTOFF:
                response = None
            if status in ("Resolved","Reopened"):
                base = response or created
                steps = {"P1": (24,460),"P2": (32,1120),"P3": (45,2580),"P4": (90,4250),"unknown": (60,2700)}
                lo, hi = steps[computed]
                resolved = min(base + timedelta(minutes=rng.randint(lo,hi)), CUTOFF - timedelta(minutes=1))
            if rng.random() < .08:
                response = None
        role = group
        if case.access == "restricted":
            role = staff_groups[private_cases.index(case)] if case in private_cases else group
        notes = note_text(rng,case,status,style,version) if split == "historical" else ""
        intent = "report failure"
        if "mailbox" in case.cause.lower() and "entitlement" in case.cause.lower():
            intent = "request access"
        if split != "historical" and kind == "ordinary" and rng.random() < .21:
            intent = rng.choice(["how-to","change request"])
            if intent == "how-to":
                body += " Is there a supported way I can check this myself?"
            else:
                body += " Can support update the approved setting for our team?"
        row = dict(zip(TICKET_FIELDS, [ticket_id,timestamp(created),timestamp(response),timestamp(resolved),
            status, 1 + (rng.random()<.08) if status == "Reopened" else 0,title,body,symptoms,
            "","",impact,urgency,computed,reported,intent,app_name,version,case.env,service,role,
            dept,reporter,rng.choice(PLACES) if rng.random() < .62 else "",
            "Unresolved" if status == "Reopened" else status,notes,tried,case.access]))
        key = dict.fromkeys(KEY_FIELDS,"")
        key.update(ticket_id=ticket_id, cluster_id=case.cluster, root_cause_code=case.nr,
                   is_hard_negative=str(kind=="hard_negative").lower(), is_ambiguous=str(kind=="ambiguous").lower(),
                   fix_valid_for_versions=";".join(case.valid_versions) if case.nr else "",
                   label_original=" / ".join(LABELS[case.label]), label_reviewed=" / ".join(LABELS[case.label]),
                   label_changed="false", set=split, scenario_type=kind, resolution_note_style=style,
                   run_access="standard" if split != "historical" else "")
        tables.setdefault(split, []).append(row)
        keys.append(key)
        cases_by_id[ticket_id] = case
        if split == "historical":
            if case.cluster:
                history_by_cluster[case.cluster].append((row,key))
            if kind == "hard_negative":
                history_by_pair[case.pair].append((row,key))
        return row,key

    employees = sorted(EMPLOYEES.items())
    for i, (case,kind,ix,j) in enumerate(historical):
        day = rng.randrange(DAYS)
        if kind == "duplicate" and ix in (1, 35):
            release_day = (datetime(2026, 5 if ix==1 else 10, 19, tzinfo=IST)-HIST_START).days
            day = release_day + rng.randrange(8) if j < 22 else rng.randrange(release_day,DAYS)
        created = business_time(rng,HIST_START,day)
        add("historical",case,kind,created,states[i],styles[i],j)

    # Store independently reviewed labels while preserving realistic initial disagreements.
    def apply_label_disputes(split, count):
        items = [k for k in keys if k["set"]==split and k["is_ambiguous"]=="false"]
        for key in rng.sample(items,count):
            original = NEIGHBORS[cases_by_id[key["ticket_id"]].label]
            key["label_original"] = " / ".join(LABELS[original])
            key["label_changed"] = "true"
    apply_label_disputes("historical",46)

    articles = []
    article_cases = [c for c in cases[:21] if not c.weak]
    assert len(article_cases)==20
    for i,c in enumerate(article_cases + article_cases[:5] + [cases[14],cases[44]],1):
        app, _, _, _, group = APPS[c.app]
        category, subcategory = LABELS[c.label]
        status = "under_review" if i > 25 else "approved"
        access = "restricted" if i in (21,23,25) else "public"
        article_id = f"KB-{i:04}"
        title = {"approved":f"{app}: {c.title}", "under_review":f"{app}: proposed {c.title.lower()} procedure"}[status]
        if 21 <= i <= 25:
            title = f"{app}: verification after {c.title.lower()}"
        article = dict(zip(ARTICLE_FIELDS,[article_id,title,
            f"1. {c.fix}.\n2. {c.verify}.",
            f"Check the exact symptoms, {c.env} environment and allowed versions. Expected observation: {c.clue}. Use only the approved access and ownership workflow.",
            category,subcategory,app,";".join(c.valid_versions),group,"1.0","2026-11-15" if status=="approved" else "",
            "2027-05-15" if status=="approved" else "2026-12-15",status,access,c.cluster]))
        articles.append(article)
        key = dict.fromkeys(KEY_FIELDS,"")
        key.update(article_id=article_id,cluster_id=c.cluster,root_cause_code=c.nr,
                   fix_valid_for_versions=article["applicable_versions"],set="knowledge",
                   scenario_type=status, label_reviewed=" / ".join(LABELS[c.label]))
        keys.append(key)

    wrong_version = [
        replace(cases[29], nr="RC-V-NEW-01", versions="a", cluster="", weak=False,
                clue="VPN Client 3.8 breaks after changing networks; the error only says reconnecting",
                cause="The 3.8 connection selection remains bound to a removed managed profile",
                fix="Have Endpoint Support reapply the currently approved 3.8 connection selection"),
        replace(cases[59], nr="RC-I-NEW-02", versions="a", cluster="", weak=False,
                clue="Identity Portal 2.3 shows ID-MFA-17 after the approval app returns control",
                cause="The 2.3 sign-in session references an inactive device enrollment record",
                fix="Route to Identity Support to reconcile the approved enrollment record"),
    ]
    new_items = {
        "F":["quarterly rebates","contract settlements","mobile expenses"],
        "V":["temporary receiving bay","satellite training room","Depot South"],
        "M":["supplier escalations","regional events","after-hours queue"],
        "I":["facilities checkout","course booking","temporary contractor access"],
    }
    tuning_cases = [c for c in cases if int(c.pair[-1]) in ((2,4,7) if c.app == "F" else (1,4,7))]
    partition = {"tuning": tuning_cases, "evaluation": [c for c in cases if c not in tuning_cases]}
    eval_examples = defaultdict(list)
    for split in ("tuning","evaluation"):
        for kind, count in MIX[split].items():
            for j in range(count):
                held_pool = partition[split]
                if kind == "duplicate":
                    c = held_pool[j % len(held_pool)]
                elif kind == "hard_negative":
                    pair_pool = [x for x in held_pool if x in paired]
                    c = pair_pool[j % len(pair_pool)]
                elif kind == "ambiguous":
                    c = replace(held_pool[j % len(held_pool)],nr="",cluster="")
                elif kind == "restricted":
                    group = private_cases[:4] if split=="tuning" else private_cases[4:]
                    c = group[j % len(group)]
                elif split == "evaluation" and j < 2:
                    c = wrong_version[j]
                else:
                    ix = j % len(templates)
                    t = templates[ix]
                    extra = 0 if split=="tuning" else (1 if j<20 else 2)
                    c = scoped(t,new_items[t[0]][extra],f"RC-{split.upper()}-{j:03}")
                day = rng.randrange(2,12) if split == "tuning" else rng.randrange(12,26)
                row,key = add(split,c,kind,business_time(rng,CUTOFF,day),"Unresolved","",j)
                if split == "evaluation":
                    eval_examples[kind].append((row,key,c))
        apply_label_disputes(split,2 if split=="tuning" else 4)

    demo_choices = {}
    demo_choices["strong"] = [next(x for x in eval_examples["duplicate"] if x[2].app == app and not x[2].weak) for app in APPS]
    demo_choices["weak"] = [next(x for x in eval_examples["duplicate"] if x[2] == c)
                            for c in [cases[14],cases[44]]]
    demo_choices["no_evidence"] = [next(x for x in eval_examples["ordinary"] if x[2] == c)
                                   for c in wrong_version]
    demo_choices["restricted"] = eval_examples["restricted"][:1]
    demo_choices["ambiguous"] = eval_examples["ambiguous"][:1]
    for action, examples in demo_choices.items():
        for j,(testrow,k,c) in enumerate(examples):
            row,key = add("demo",c,action if action != "weak" else "weak",
                          business_time(rng,CUTOFF,28+j%2),"Unresolved","",10+j,
                          version=testrow["app_version"])
            key["scenario_type"] = action
            if action == "weak":
                key["run_access"] = "standard"

    historical_keys = {k["ticket_id"]: k for k in keys if k["set"] == "historical"}
    history_rows = {row["ticket_id"]: row for row in tables["historical"]}
    kb_by_cluster = defaultdict(list)
    for article in articles:
        kb_by_cluster[article["related_clusters"]].append(article)

    for k in keys:
        ticket_id = k["ticket_id"]
        if not ticket_id:
            continue
        c = cases_by_id[ticket_id]
        if k["is_hard_negative"] == "true":
            conflicts = [(r,x) for r,x in history_by_pair[c.pair] if x["root_cause_code"] != c.nr]
            assert conflicts, ticket_id
            k["lookalike_ticket_id"] = conflicts[0][0]["ticket_id"]
        if k["set"] == "historical":
            continue
        row = next(r for r in tables[k["set"]] if r["ticket_id"] == ticket_id)
        allowed_tickets = [r["ticket_id"] for r,x in history_by_cluster[c.cluster]
                           if r["status"] == "Resolved" and r["app_version"] == row["app_version"]
                           and r["environment"] == row["environment"] and r["access_level"] == "public"
                           and x["resolution_note_style"] != "vague"]
        allowed_kb = [a["article_id"] for a in kb_by_cluster[c.cluster]
                      if a["status"] == "approved" and a["access_level"] == "public"
                      and row["app_version"] in a["applicable_versions"].split(";")]
        supported = bool(allowed_tickets or allowed_kb) and k["is_ambiguous"] != "true"
        k["eligible_source_ids"] = ";".join(allowed_tickets + allowed_kb)
        k["expected_decision"] = "recommend" if supported else "escalate"
        k["expected_escalation_reason"] = "" if supported else (
            "AMBIGUOUS" if k["is_ambiguous"] == "true" else "NO_EVIDENCE")

    by_ticket = {k["ticket_id"]: k for k in keys if k["ticket_id"]}
    all_tickets = [t for rows in tables.values() for t in rows]
    ticket_by_id = {t["ticket_id"]: t for t in all_tickets}
    for t in all_tickets:
        original = t["title"]
        if t["description"].startswith("Caller reports: "):
            t["description"] = t["description"].replace("Caller reports: ", "Phone intake. ", 1)
        assert t["title"] == original

    checks = {}
    def require(name, condition):
        if not condition:
            raise ValueError(f"Validation failed: {name}")
        checks[name] = "pass"

    def grouped(split):
        return Counter(k["scenario_type"] for k in by_ticket.values() if k["set"] == split)

    require("counts_and_set_composition", all(grouped(split) == Counter(mix) for split,mix in MIX.items()))
    require("unique_ids_and_disjoint_ticket_sets", len(ticket_by_id)==len(all_tickets)==2610)
    require("tuning_evaluation_cluster_separation",
        not ({k["cluster_id"] for k in by_ticket.values() if k["set"]=="tuning" and k["cluster_id"]} &
             {k["cluster_id"] for k in by_ticket.values() if k["set"]=="evaluation" and k["cluster_id"]}))
    require("date_windows", all(
        (HIST_START <= datetime.fromisoformat(r["created_at"]) < CUTOFF) if split=="historical" else
        (CUTOFF <= datetime.fromisoformat(r["created_at"]) < CUTOFF + timedelta(days=31))
        for split, rows in tables.items() for r in rows))
    require("chronological_timestamps", all(
        list(ts) == sorted(ts) for r in all_tickets
        if (ts := [datetime.fromisoformat(r[f]) for f in ("created_at","first_response_at","resolved_at") if r[f]])))
    require("historical_status_mix", Counter(r["status"] for r in tables["historical"]) == Counter(STATUS_COUNTS))
    require("resolution_timestamp_status", all(bool(r["resolved_at"]) == (r["status"] in ("Resolved","Reopened")) for r in all_tickets))
    require("reopen_count_status", all(bool(r["reopened_count"]) == (r["status"] == "Reopened") for r in all_tickets))
    require("taxonomy", all(k["label_reviewed"] in {" / ".join(v) for v in LABELS.values()} for k in keys))
    require("intake_does_not_expose_predictions_or_outcomes", all(
        not any(r[f] for f in ("category","subcategory","first_response_at","resolved_at","resolution_notes"))
        for split in ("tuning","evaluation","demo") for r in tables[split]))
    require("priority", all(r["priority"] == priority(r["impact"], r["urgency"]) for r in all_tickets))
    require("application_versions", all(r["app_version"] in {app:v for app,*v,_,_ in APPS.values()}[r["application"]] for r in all_tickets))
    require("reporter_department_consistency", len({t["reporter_department"] for t in all_tickets}) == 6
            and all(EMPLOYEES[r["reporter_name"]]==r["reporter_department"] for r in all_tickets))
    require("answer_key_separation", all(set(r)==set(TICKET_FIELDS) and not set(r).intersection(set(KEY_FIELDS)-{"ticket_id"}) for r in all_tickets))
    require("restricted_tickets_per_set", {s:sum(r["access_level"]=="restricted" for r in rows) for s,rows in tables.items()} ==
            {"historical":80,"tuning":5,"evaluation":10,"demo":1})
    require("approved_and_restricted_articles", Counter(a["status"] for a in articles)=={"approved":25,"under_review":2}
            and sum(a["access_level"]=="restricted" and a["status"]=="approved" for a in articles)==3
            and len({a["related_clusters"] for a in articles if a["status"]=="approved"})==20)
    require("relabel_counts", Counter(k["set"] for k in keys if k["label_changed"]=="true") ==
            {"historical":46,"tuning":2,"evaluation":4})
    require("hard_negatives_have_different_cause_same_title", all(
        k["lookalike_ticket_id"] in history_rows
        and historical_keys[k["lookalike_ticket_id"]]["root_cause_code"] != k["root_cause_code"]
        and ticket_by_id[k["lookalike_ticket_id"]]["title"] == ticket_by_id[k["ticket_id"]]["title"]
        for k in by_ticket.values() if k["is_hard_negative"]=="true"))
    require("note_style_mix", Counter(k["resolution_note_style"] for k in historical_keys.values()) ==
            {s:23*t for s,t in STYLE_TARGET.items()})
    sizes = Counter(k["cluster_id"] for k in historical_keys.values() if k["scenario_type"]=="duplicate")
    require("pasted_detail_contains_error_code", all(error_code.search(history_rows[k["ticket_id"]]["resolution_notes"])
            for k in historical_keys.values() if k["resolution_note_style"]=="pasted_detail"))
    require("cluster_count_sizes", len(sizes)==60 and all(15<=size<=40 for size in sizes.values()))
    require("ordinary_historical_unique_roots", len({k["root_cause_code"] for k in historical_keys.values()
            if k["scenario_type"]=="ordinary"})==300)
    require("unique_title_description_pairs", len({(r["title"],r["description"]) for r in all_tickets})==len(all_tickets))
    require("demo_scenarios_and_expected_decisions", all(
        (k["expected_decision"]=="recommend") == (k["scenario_type"]=="strong")
        for k in by_ticket.values() if k["set"]=="demo"))
    approved_public_ids = {a["article_id"] for a in articles if a["status"]=="approved" and a["access_level"]=="public"}
    resolved_public_ids = {r["ticket_id"] for r in tables["historical"] if r["status"]=="Resolved" and
                           r["access_level"]=="public" and by_ticket[r["ticket_id"]]["resolution_note_style"]!="vague"}
    require("expected_evidence_access_and_status", all(
        not k["eligible_source_ids"] or (
            set(k["eligible_source_ids"].split(";")) <= (resolved_public_ids | approved_public_ids))
        for k in by_ticket.values()))
    require("expected_sources_match_application_and_version", all(
        (sid in history_rows and history_rows[sid]["application"]==ticket_by_id[k["ticket_id"]]["application"]
         and history_rows[sid]["app_version"]==ticket_by_id[k["ticket_id"]]["app_version"]
         and history_rows[sid]["environment"]==ticket_by_id[k["ticket_id"]]["environment"])
        or (sid in approved_public_ids and any(a["article_id"]==sid
            and a["application"]==ticket_by_id[k["ticket_id"]]["application"]
            and ticket_by_id[k["ticket_id"]]["app_version"] in a["applicable_versions"].split(";") for a in articles))
        for k in by_ticket.values() if k["eligible_source_ids"] for sid in k["eligible_source_ids"].split(";")))
    require("heldout_hard_negative_coverage", all(
        k["expected_decision"] == "recommend" for k in by_ticket.values()
        if k["is_hard_negative"]=="true" and k["set"]!="historical"))
    require("ticket_and_article_answer_key_alignment", len(keys)==2637 and
        {k["article_id"] for k in keys if k["article_id"]}=={a["article_id"] for a in articles})

    review_rng = random.Random(SEED + 47)
    sample = review_rng.sample(all_tickets,131)
    review_rows = [{
        "ticket_id":r["ticket_id"], "set":by_ticket[r["ticket_id"]]["set"],
        "department":r["reporter_department"], "application":r["application"], "version":r["app_version"],
        "status":r["status"], "priority":r["priority"], "issue":r["description"],
        "resolution_notes":r["resolution_notes"], "scenario":by_ticket[r["ticket_id"]]["scenario_type"],
        "expected_decision":by_ticket[r["ticket_id"]]["expected_decision"],
    } for r in sample]

    runtime = output / "runtime"
    private = output / "private"
    runtime.mkdir(parents=True,exist_ok=True)
    private.mkdir(parents=True,exist_ok=True)
    for split, rows in tables.items():
        write_csv(runtime / f"{split}_tickets.csv",TICKET_FIELDS,rows)
    write_csv(runtime / "knowledge_articles.csv",ARTICLE_FIELDS,articles)
    write_csv(private / "answer_key.csv",KEY_FIELDS,keys)
    write_csv(private / "review_sample.csv", list(review_rows[0]), review_rows)
    for filename in ("generate_dataset.py","recurring_cases.psv","ordinary_cases.psv","scopes.json","paraphrases.psv"):
        (private / filename).write_bytes((source / filename).read_bytes())
    file_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in list(runtime.glob("*.csv")) + [private/"answer_key.csv",private/"review_sample.csv"]}
    checks["csv_readback"] = "pass"
    for path in list(runtime.glob("*.csv")) + [private/"answer_key.csv",private/"review_sample.csv"]:
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader = csv.DictReader(f)
            recs = list(reader)
        assert all(None not in r and all(v is not None for v in r.values()) for r in recs), path
    manifest = {
        "dataset_version":"1.0.0","seed":SEED,"synthetic":True,
        "source":"Panel-verified documentation, Section 8",
        "counts":{**{split:len(rows) for split,rows in tables.items()},"articles":len(articles)},
        "split_mix":MIX, "historical_status_counts":STATUS_COUNTS,
        "note_style_counts":dict(Counter(k["resolution_note_style"] for k in historical_keys.values())),
        "department_counts":dict(Counter(r["reporter_department"] for r in all_tickets)),
        "evaluation_expected_outcome_counts":dict(Counter(
            k["expected_escalation_reason"] or k["expected_decision"] for k in keys if k["set"]=="evaluation")),
        "sha256":file_hashes, "validation":checks,
        "random_realism_review_sample_count":len(review_rows),
        "notes":[
            "An original resolved_at is retained on reopened historical cases.",
            "Minimal resolved notes retain a short action to satisfy the source-fix rule. Vague notes can omit it.",
            "All 230 pasted-detail notes contain a scenario-specific error code. Held-out recurring reports have independently written symptom and context phrasing.",
            "Intake and historical ticket files have category and subcategory columns unfilled. Reviewed labels are evaluator-only.",
            "Expected outcomes are scenario labels for a standard access run, not application benchmark results.",
            "Reviewed a reproducible 131-ticket sample for ticket voice, believable impact, and closure notes. The generator preserves synthetic variation and is not a substitute for service desk review.",
        ],
    }
    (private/"generation_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8",newline="\n")
    (runtime/"README.md").write_text(RUNTIME_README,encoding="utf-8",newline="\n")
    (private/"README.md").write_text(PRIVATE_README,encoding="utf-8",newline="\n")
    zip_folder(output/"it_ticket_dataset_v1.zip",runtime)
    zip_folder(output/"it_ticket_evaluation_v1.zip",private)
    print(json.dumps({"output":str(output.resolve()),"manifest":manifest},indent=2))

EMPLOYEES = {f"{first} {last}": department for (first,last),department in zip(
    [(a,b) for a in FIRST for b in LAST],
    [d for _ in range(len(FIRST)*len(LAST)) for d in WORK],
)}

RUNTIME_README = """# Synthetic IT Ticket Dataset v1.0.0

One fictional organization's internal IT help desk. The records cover Finance, HR,
Operations, Sales, Engineering, and Customer Support. Names, apps and ticket
histories are synthetic. Dates use ISO 8601 with the Asia/Kolkata UTC offset.

| File | Rows | Use |
| --- | ---: | --- |
| historical_tickets.csv | 2,300 | Historical database |
| tuning_tickets.csv | 100 | Tuning inputs only |
| evaluation_tickets.csv | 200 | Final evaluation inputs only |
| demo_tickets.csv | 10 | Live demonstration inputs only |
| knowledge_articles.csv | 27 | 25 approved and 2 under review |

For recommendation retrieval, use historical rows with status Resolved and
approved articles. Apply the analyst's access filter before ranking, display,
or model input. Treat records marked Reopened as pending review. The full
history includes incomplete notes and non-resolved records for database and
audit use. An approved article can still be restricted. Drop related_clusters
from runtime model context, search text and exports. It is carried as reference
metadata per the documentation.

The tuning, evaluation and demo rows use status Unresolved at intake, with
blank first_response_at, resolved_at and resolution_notes. Category and
subcategory are empty placeholders for workflow predictions. A ticket marked
Reopened in the historical database retains its original resolution time.
Keep recommendation and analyst-confirmed outcome events in the application's
audit store. Synthetic historical timings do not constitute a measured
manual-versus-assisted MTTR comparison.

See the separate evaluator package for expected answers and reproduction.
"""

PRIVATE_README = """# Evaluator materials v1.0.0

Keep this package outside the search index, application input, and prompt context.

- answer_key.csv has one row per ticket or article. Use label_reviewed for
  scoring. On held-out tickets, eligible_source_ids lists version-compatible,
  access-eligible, actionable sources from the fixed database for a standard
  access analyst. For restricted cases, compare a standard run with an
  authorized analyst run using the appropriate assignment group.
- generation_manifest.json records the seed, counts, distribution, file hashes,
  and data validation checks.
- review_sample.csv is a reproducible 131-ticket sample for realism review.
- generate_dataset.py, recurring_cases.psv, ordinary_cases.psv, scopes.json and paraphrases.psv
  reproduce both packages. With Python 3.10 or newer and no external
  dependencies, run: python generate_dataset.py --output generated

The 60 recurring root causes were authored first. The 300 historical
ordinary cases use distinct internal items with a consistent intervention
and verification check. Some text patterns repeat because this is a
synthetic scenario dataset. The validation checks confirm data properties.
They are independent of measured application performance or analyst utility.
"""

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    generate(Path(__file__).resolve().parent,args.output.resolve())
