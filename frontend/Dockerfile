# syntax=docker/dockerfile:1
FROM infyartifactory.jfrog.io/rai-jp/nginx:alpine
COPY dist/ /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
RUN chmod -R a+rX /usr/share/nginx/html
EXPOSE 80
LABEL version="1.0.0" service="frontend"
CMD ["nginx", "-g", "daemon off;"]
