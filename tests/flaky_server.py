"""Test server: closes the first connection without an answer, answers the second with error 500 (as Syncthing does
when another program holds its config.xml), then replies {"myID": "ok"}.
Prints its port. Stops after the first real answer, or after 60 seconds.
"""
import re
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
    got = c.recv(4096)
    if n > 1:
        # Take the whole request first: closing with unread data resets the connection and the answer can get lost.
        while b"\r\n\r\n" not in got or len(got.split(b"\r\n\r\n", 1)[1]) < int(re.search(rb"content-length: *(\d+)", got, re.I).group(1)):
            got += c.recv(4096)
        busy = n == 2
        body = b"rename config.xml: Access is denied." if busy else b'{"myID": "ok"}'
        c.sendall(b"HTTP/1.1 " + (b"500 Internal Server Error" if busy else b"200 OK") + b"\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)
        c.close()
        if busy:
            continue
        break
    c.close()
