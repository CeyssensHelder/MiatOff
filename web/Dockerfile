FROM node:24-alpine
WORKDIR /app
COPY LICENSE NOTICE ./
COPY --chown=node:node meters/designer ./meters/designer
COPY --chown=node:node meters/fonts ./meters/fonts
COPY --chown=node:node web/server.mjs ./web/server.mjs
RUN mkdir /data && chown node:node /data
USER node
ENV HOST=0.0.0.0 PORT=8080 MIATOFF_WEB_DATA=/data
EXPOSE 8080
CMD ["node", "web/server.mjs"]
