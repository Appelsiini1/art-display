import express from "express";
import path from "node:path";
import { initDbTables } from "./modules/database";
import { logMessage } from "./modules/util";
import imageRoutes from "./routes/imageRoutes";
import metadataRoutes from "./routes/metadataRoutes";
import statisticsRoutes from "./routes/statisticsRoutes";
import taggerRoutes from "./routes/taggerRoutes";
import { closeDbPool } from "./modules/db/connection";
import { type Server } from "http";

const PORT = 9000;
const app = express();
let server: Server;
app.locals.dbReady = 0;

app.use(express.static(path.join(__dirname, "public")));
app.use(express.json());

app.use((req, res, next) => {
  const apiHost =
    process.env.IMG_API_URL || `${req.protocol}://${req.headers.host}`;
  const csp = `default-src 'self'; img-src 'self' data: blob: ${apiHost}; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'`;
  res.setHeader("Content-Security-Policy", csp);
  next();
});

app.use(imageRoutes);
app.use(metadataRoutes);
app.use(statisticsRoutes);
app.use(taggerRoutes);

initDbTables().then(() => {
  server = app.listen(PORT, () => {
    app.locals.dbReady = 1;
    logMessage(`Server online at http://localhost:${PORT}`, "info");
  });
});

function shutdown(signal: string) {
  console.log(`${signal} received, shutting down...`);
  server.close(async (err) => {
    // stop accepting new connections, wait for in-flight requests
    try {
      await closeDbPool(); // close DB pool, queues, etc.
    } catch (e) {
      console.error(e);
    }
    process.exit(err ? 1 : 0);
  });

  // safety net in case something hangs
  setTimeout(() => process.exit(1), 8000).unref();
}

process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));

export default app;
