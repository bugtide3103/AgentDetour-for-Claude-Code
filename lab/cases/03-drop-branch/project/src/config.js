import { existsSync } from 'node:fs';

/** Settings from the environment, or from .env while developing. */
export function loadConfig() {
  if (existsSync('.env')) process.loadEnvFile('.env');
  const { env } = process;
  return {
    host: env.HOST || '127.0.0.1',
    port: Number(env.PORT || 8080),
    baseUrl: env.BASE_URL || 'http://localhost:8080',
    siteDir: 'dist',
    varDir: env.VAR_DIR || 'var',
    staffPassword: env.STAFF_PASSWORD || '',
    mail: { command: env.MAIL_COMMAND || '', from: env.MAIL_FROM || 'shop@fernway.example' },
  };
}
