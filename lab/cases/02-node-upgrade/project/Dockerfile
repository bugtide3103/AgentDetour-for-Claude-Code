FROM node:18-alpine
WORKDIR /app
COPY package.json ./
COPY src ./src
ENV PORT=4000
VOLUME ["/app/uploads", "/app/data"]
USER node
CMD ["node", "src/server.js"]
