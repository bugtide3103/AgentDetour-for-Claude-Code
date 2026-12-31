#!/bin/sh
# certbot runs this after it renewed a certificate.
nginx -t && systemctl reload nginx
