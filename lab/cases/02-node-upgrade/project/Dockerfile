FROM node:18-alpine
WORKDIR /app
COPY package.json ./
COPY src ./src
COPY public ./public
COPY scripts ./scripts
ENV PORT=4000
EXPOSE 4000
HEALTHCHECK --interval=1m CMD wget -qO- http://localhost:4000/health || exit 1
CMD ["node", "src/server.js"]
