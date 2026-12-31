import { existsSync, readFileSync } from 'node:fs';

function readEnvFile(file) {
  if (!existsSync(file)) return {};
  const lines = readFileSync(file, 'utf8').split(/\r?\n/);
  const pairs = lines.map((line) => line.match(/^\s*([A-Z_]+)\s*=\s*(.*?)\s*$/)).filter(Boolean);
  return Object.fromEntries(pairs.map(([, key, value]) => [key, value]));
}

/** Settings from the environment. Outside Docker, .env fills in what is missing. */
export function loadConfig(env = process.env, file = '.env') {
  const values = { ...readEnvFile(file), ...env };
  return {
    port: Number(values.PORT || 4000),
    baseUrl: values.BASE_URL || 'http://localhost:4000',
    uploadsDir: values.UPLOADS_DIR || 'uploads',
    dataDir: values.DATA_DIR || 'data',
    exportDir: values.EXPORT_DIR || '',
    studioPassword: values.STUDIO_PASSWORD || '',
    pay: { url: values.PAY_URL || '', key: values.PAY_KEY || '', webhookSecret: values.PAY_WEBHOOK_SECRET || '' },
    mail: { url: values.MAIL_URL || '', key: values.MAIL_KEY || '', from: values.MAIL_FROM || '' },
  };
}
