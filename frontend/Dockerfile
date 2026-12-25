# Build stage
FROM node:20-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN DISABLE_ESLINT_PLUGIN=true npm run build

# Production stage — serve with nginx
FROM nginx:alpine
COPY --from=builder /app/build /usr/share/nginx/html

# nginx config to support React Router + proxy to backend
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]