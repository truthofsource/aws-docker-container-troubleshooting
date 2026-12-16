import os

bind = f"{os.environ.get('LAB_BIND', '0.0.0.0')}:8080"
workers = 1
threads = 4
accesslog = "-"
errorlog = "-"
worker_tmp_dir = "/tmp"
