"""Test server: closes the first two connections without an answer, then replies {"myID": "ok"}.
Prints its port. Stops after the first real answer, or after 60 seconds.
"""
import socket
import time

s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen(5)
s.settimeout(60)
print(s.getsockname()[1], flush=True)
end, n = time.time() + 60, 0
while time.time() < end:
    c, _ = s.accept()
    n += 1
    c.recv(4096)
    if n > 2:
        body = b'{"myID": "ok"}'
        c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
        c.close()
        break
    c.close()
