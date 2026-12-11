// PM2 (Node) process manager: npm i -g pm2 && pm2 start ecosystem.config.js && pm2 save && pm2 startup
module.exports = { apps: [{ name: "algo-command-center", script: "run.py", interpreter: process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python", args: "--no-browser", autorestart: true, env: { MODE: "DEMO" } }] };
