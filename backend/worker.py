import os
import sys
from redis import Redis
from rq import Worker, Queue, Connection

redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
conn = Redis.from_url(redis_url)

if __name__ == '__main__':
    with Connection(conn):
        qs = sys.argv[1:] or ['default']
        w = Worker(qs)
        w.work()
