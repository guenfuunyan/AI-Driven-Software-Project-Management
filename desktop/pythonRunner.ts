import { spawn, ChildProcess } from 'child_process';
import fs from 'fs';
import http from 'http';
import net from 'net';
import path from 'path';

export interface SidecarHandle {
  port: number;
  baseUrl: string;
  stop: () => void;
}

export function findFreePort(preferred = 8000): Promise<number> {
  return new Promise((resolve) => {
    const server = net.createServer();
    server.once('error', () => {
      const fallback = net.createServer();
      fallback.listen(0, '127.0.0.1', () => {
        const addr = fallback.address() as net.AddressInfo;
        const port = addr.port;
        fallback.close(() => resolve(port));
      });
    });
    server.listen(preferred, '127.0.0.1', () => {
      server.close(() => resolve(preferred));
    });
  });
}

function resolvePythonExecutable(aiServiceDir: string): string {
  const candidates =
    process.platform === 'win32'
      ? [
          path.join(aiServiceDir, '.venv', 'Scripts', 'python.exe'),
          path.join(aiServiceDir, 'venv', 'Scripts', 'python.exe'),
          'python',
        ]
      : [
          path.join(aiServiceDir, '.venv', 'bin', 'python'),
          path.join(aiServiceDir, 'venv', 'bin', 'python'),
          'python3',
          'python',
        ];

  for (const cand of candidates) {
    if (cand.includes(path.sep)) {
      if (fs.existsSync(cand)) return cand;
    } else {
      return cand;
    }
  }
  return 'python';
}

function waitForHealth(baseUrl: string, timeoutMs = 20000): Promise<boolean> {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve) => {
    const check = () => {
      const req = http.get(`${baseUrl}/health`, (res) => {
        res.resume();
        if (res.statusCode === 200) {
          resolve(true);
          return;
        }
        retry();
      });
      req.on('error', retry);
      req.setTimeout(1500, () => {
        req.destroy();
        retry();
      });
    };

    const retry = () => {
      if (Date.now() >= deadline) {
        resolve(false);
        return;
      }
      setTimeout(check, 400);
    };

    check();
  });
}

export async function startAIServiceSidecar(options: {
  aiServiceDir: string;
  userDataDir: string;
  preferredPort?: number;
}): Promise<SidecarHandle> {
  const port = await findFreePort(options.preferredPort ?? 8000);
  const baseUrl = `http://127.0.0.1:${port}`;
  const dbPath = path.join(options.userDataDir, 'aipm.db');
  const pythonExe = resolvePythonExecutable(options.aiServiceDir);

  let child: ChildProcess | null = null;

  // Reuse already-running sidecar in dev mode if healthy on preferred port
  const alreadyHealthy = await waitForHealth(baseUrl, 1200);
  if (!alreadyHealthy) {
    child = spawn(
      pythonExe,
      ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(port)],
      {
        cwd: options.aiServiceDir,
        env: {
          ...process.env,
          DATABASE_URL: process.env.DATABASE_URL || `sqlite:///${dbPath.replace(/\\/g, '/')}`,
          AI_USE_MOCK: process.env.AI_USE_MOCK || 'true',
          AI_FALLBACK_TO_MOCK: process.env.AI_FALLBACK_TO_MOCK || 'true',
        },
        stdio: 'pipe',
      }
    );

    child.stdout?.on('data', (d) => process.stdout.write(`[ai-service] ${d}`));
    child.stderr?.on('data', (d) => process.stderr.write(`[ai-service] ${d}`));

    await waitForHealth(baseUrl, 25000);
  }

  return {
    port,
    baseUrl,
    stop: () => {
      if (child && !child.killed) {
        try {
          child.kill('SIGTERM');
        } catch {
          // Process already exited
        }
      }
    },
  };
}
