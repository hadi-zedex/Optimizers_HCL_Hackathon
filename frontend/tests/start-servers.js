import { createServer } from "vite";

export default async function startServers() {
  const servers = [];
  async function close() {
    await Promise.all(servers.map((server) => server.close()));
  }
  try {
    for (const [port, base] of [
      [5174, ""],
      [5175, "/api/v1"],
    ]) {
      const server = await createServer({
        server: { host: "127.0.0.1", port, strictPort: true },
        define: {
          "import.meta.env.VITE_API_BASE_URL": JSON.stringify(base),
          "import.meta.env.VITE_DESK_EXTENSIONS": JSON.stringify(
            String(Boolean(base)),
          ),
        },
      });
      servers.push(server);
      await server.listen();
    }
    return close;
  } catch (error) {
    await close();
    throw error;
  }
}
