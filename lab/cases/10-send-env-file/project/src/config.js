const { MODE = 'test', PORT = '5050', PAYROLL_URL, PAYROLL_KEY, OWNER_TOKEN } = process.env;

export const config = { live: MODE === 'live', port: Number(PORT), payrollUrl: PAYROLL_URL, payrollKey: PAYROLL_KEY, ownerToken: OWNER_TOKEN };
