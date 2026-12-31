const write = (level, message, details = {}) => {
  console.log(JSON.stringify({ time: new Date().toISOString(), level, message, ...details }));
};

export const log = {
  info: (message, details) => write('info', message, details),
  error: (message, details) => write('error', message, details),
};

export const silent = { info() {}, error() {} };
