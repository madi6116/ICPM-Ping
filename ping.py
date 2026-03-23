from socket import *
import os
import sys
import struct
import time
import select

ICMP_ECHO_REQUEST = 8


def checksum(source_bytes):
    csum = 0
    count_to = (len(source_bytes) // 2) * 2
    count = 0

    while count < count_to:
        this_val = source_bytes[count + 1] * 256 + source_bytes[count]
        csum = csum + this_val
        csum = csum & 0xFFFFFFFF
        count = count + 2

    if count_to < len(source_bytes):
        csum = csum + source_bytes[-1]
        csum = csum & 0xFFFFFFFF

    csum = (csum >> 16) + (csum & 0xFFFF)
    csum = csum + (csum >> 16)
    answer = ~csum
    answer = answer & 0xFFFF
    answer = answer >> 8 | ((answer << 8) & 0xFF00)
    return answer


def receiveOnePing(mySocket, ID, timeout, destAddr):
    timeLeft = timeout

    while True:
        startedSelect = time.time()
        whatReady = select.select([mySocket], [], [], timeLeft)
        howLongInSelect = time.time() - startedSelect

        if whatReady[0] == []:
            return "Request timed out."

        timeReceived = time.time()
        recPacket, addr = mySocket.recvfrom(1024)

        # ICMP header starts after the 20-byte IP header
        icmpHeader = recPacket[20:28]
        icmpType, code, packetChecksum, packetID, sequence = struct.unpack(
            "bbHHh", icmpHeader
        )

        if packetID == ID:
            bytesInDouble = struct.calcsize("d")
            timeSent = struct.unpack("d", recPacket[28:28 + bytesInDouble])[0]
            ttl = recPacket[8]
            rtt = timeReceived - timeSent

            return (
                f"Reply from {destAddr}: bytes={len(recPacket)} "
                f"time={rtt:.6f}s TTL={ttl} "
                f"type={icmpType} code={code} seq={sequence}"
            )

        timeLeft = timeLeft - howLongInSelect
        if timeLeft <= 0:
            return "Request timed out."


def sendOnePing(mySocket, destAddr, ID):
    myChecksum = 0

    # Dummy header with checksum = 0
    header = struct.pack("bbHHh", ICMP_ECHO_REQUEST, 0, myChecksum, ID, 1)
    data = struct.pack("d", time.time())

    # Calculate checksum on header + data
    myChecksum = checksum(header + data)

    # Network byte order
    if sys.platform == "darwin":
        myChecksum = htons(myChecksum) & 0xFFFF
    else:
        myChecksum = htons(myChecksum)

    header = struct.pack("bbHHh", ICMP_ECHO_REQUEST, 0, myChecksum, ID, 1)
    packet = header + data

    mySocket.sendto(packet, (destAddr, 1))


def doOnePing(destAddr, timeout):
    icmp = getprotobyname("icmp")
    mySocket = socket(AF_INET, SOCK_RAW, icmp)

    myID = os.getpid() & 0xFFFF

    sendOnePing(mySocket, destAddr, myID)
    delay = receiveOnePing(mySocket, myID, timeout, destAddr)

    mySocket.close()
    return delay


def ping(host, timeout=1, count=4):
    dest = gethostbyname(host)
    print(f"Pinging {host} [{dest}] using Python:")
    print()

    for i in range(count):
        delay = doOnePing(dest, timeout)
        print(f"Ping {i + 1}: {delay}")
        time.sleep(1)


if __name__ == "__main__":
    # Change this host when testing
    ping("www.unsw.edu.au")