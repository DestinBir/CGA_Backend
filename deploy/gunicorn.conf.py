"""gunicorn -c deploy/gunicorn.conf.py main.wsgi:application"""
import multiprocessing
import os

bind = os.getenv('GUNICORN_BIND', '127.0.0.1:8000')
workers = int(os.getenv('GUNICORN_WORKERS', min(multiprocessing.cpu_count() * 2 + 1, 5)))
threads = int(os.getenv('GUNICORN_THREADS', 2))
timeout = 60                    # PDF and Excel exports
graceful_timeout = 30
max_requests = 1000             # recycle workers so that memory cannot creep up
max_requests_jitter = 100
accesslog = '-'
errorlog = '-'
# The path without its query string: that is where search terms and tokens travel.
access_log_format = '%(h)s "%(m)s %(U)s" %(s)s %(b)s %(M)sms'
