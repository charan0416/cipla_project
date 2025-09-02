# Use a lightweight Nginx image
FROM nginx:stable-alpine

# Remove the default nginx config
RUN rm /etc/nginx/conf.d/default.conf

# Copy our custom config file
COPY nginx.conf /etc/nginx/conf.d/