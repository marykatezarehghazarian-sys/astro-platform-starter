# ── Stage 1: Node.js build ───────────────────────────────────────────────────
FROM node:20-slim AS node-build

WORKDIR /app
COPY package*.json ./
RUN npm ci --legacy-peer-deps

COPY . .
# Build with the Railway-specific config (Node standalone adapter)
RUN npx astro build --config astro.railway.config.mjs

# ── Stage 2: Final image (Node + Python) ─────────────────────────────────────
FROM node:20-slim

# Install Python, ffmpeg, and system deps
RUN apt-get update && apt-get install -y \
    python3 python3-pip python3-venv ffmpeg \
    fonts-liberation \
    --no-install-recommends && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy built Astro app
COPY --from=node-build /app/dist ./dist
COPY --from=node-build /app/node_modules ./node_modules
COPY --from=node-build /app/package.json ./

# Copy Python automation
COPY automation ./automation

# Install Python dependencies
RUN pip3 install --no-cache-dir -r automation/requirements.txt --break-system-packages

# Create data directories (SQLite + generated files)
RUN mkdir -p automation/data/scripts \
              automation/data/audio \
              automation/data/footage \
              automation/data/videos \
              automation/data/thumbnails \
              automation/data/output

# Initialize the database on first run via entrypoint
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 4321

ENV HOST=0.0.0.0
ENV PORT=4321

ENTRYPOINT ["/docker-entrypoint.sh"]
