FROM node:22-slim

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /app

# Before the code, so a code change does not reinstall every package.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
# Needs the network: next/font downloads the Geist fonts here. It does not need
# the backend, because every page that reads data renders on request.
RUN npm run build && chown -R node:node .next

USER node
EXPOSE 3000
CMD ["npm", "run", "start"]
