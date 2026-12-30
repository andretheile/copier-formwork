FROM node:22-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
ARG VITE_API_BASE=/api
ENV VITE_API_BASE=$VITE_API_BASE
RUN npm run build

FROM nginx:1.30
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
# What nginx writes when it does not run as root.
RUN touch /run/nginx.pid && chown -R nginx /run/nginx.pid /var/cache/nginx
USER nginx
EXPOSE 8080
