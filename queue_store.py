"""One Redis script per state transition. The sorted set tracks lease deadlines."""
import os
import uuid
import redis

db = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                          socket_timeout=3, decode_responses=True)
TASKS = ("smoke", "retry", "failure", "slow")
enqueue = db.register_script("""
local id = ARGV[1]
redis.call('HSET', id, 'id',id,'task',ARGV[2],'state','queued','attempt',0)
redis.call('LPUSH','fleet:history',id)
redis.call('RPUSH','fleet:ready',id)
return id
""")


def submit(task):
    if task not in TASKS:
        raise ValueError("unknown task")
    return enqueue(args=["fleet:job:" + uuid.uuid4().hex, task])


TRANSITION = """
local now = tonumber(redis.call('TIME')[1])
local function log(id, event)
  redis.call('RPUSH',id..':events',now..' '..event)
end
local function finish(id, ok, detail)
  redis.call('ZREM','fleet:leases',id)
  redis.call('HDEL',id,'token')
  local state = 'passed'
  if not ok then
    state = 'failed'
    if tonumber(redis.call('HGET',id,'attempt')) < 3 then
      redis.call('RPUSH','fleet:ready',id)
      state = 'queued'
    end
  end
  redis.call('HSET',id,'state',state)
  log(id,state..' '..detail)
end
"""
claim = db.register_script(TRANSITION + """
for _,id in ipairs(redis.call('ZRANGEBYSCORE','fleet:leases','-inf',now,'LIMIT',0,50)) do
  finish(id,false,'lease expired')
end
local id = redis.call('LPOP','fleet:ready')
if not id then return nil end
local attempt = redis.call('HINCRBY',id,'attempt',1)
redis.call('HSET',id,'state','running','worker',ARGV[1],'token',ARGV[2])
redis.call('ZADD','fleet:leases',now+12,id)
log(id,'attempt '..attempt..' on '..ARGV[1])
return {id,redis.call('HGET',id,'task'),attempt}
""")
ack = db.register_script(TRANSITION + """
local id = ARGV[1]
if redis.call('HGET',id,'token') ~= ARGV[2] then return 0 end
if tonumber(redis.call('ZSCORE','fleet:leases',id)) <= now then return 0 end
finish(id,ARGV[3]=='ok',ARGV[4])
return 1
""")


def history():
    rows = []
    for key in db.lrange("fleet:history", 0, 49):
        row = db.hgetall(key)
        row.pop("token", None)
        row["events"] = db.lrange(key + ":events", 0, -1)
        rows.append(row)
    return rows
