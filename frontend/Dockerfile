# --------------------------------------------------------------------------- #
# CloudThrift Frontend - Nginx (statique + reverse-proxy /api)
# --------------------------------------------------------------------------- #
FROM nginx:1.27-alpine

# Configuration Nginx personnalisée
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Page unique du dashboard
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
    CMD wget -q --spider http://localhost:80/ || exit 1
