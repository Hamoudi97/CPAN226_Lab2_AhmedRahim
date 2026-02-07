# This program was modified by [Ahmed Rahim] / [n01736422]

import socket
import argparse
import struct
import time

def run_server(port, output_file):
    # 1. Create a UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    
    # 2. Bind the socket to the port (0.0.0.0 means all interfaces)
    server_address = ('', port)
    print(f"[*] Server listening on port {port}")
    print(f"[*] Server will save each received file as 'received_<ip>_<port>.jpg' based on sender.")
    sock.bind(server_address)

    # 3. Keep listening for new transfers
    try:
        last_eof_time = {} # Tracks last EOF time for each client to handle multiple transfers and not overwrite files

        while True:
            f = None
            sender_filename = None
            expected_seq_num = 0  # Start sequence number 0
            buffer = {}  # Dictionary to store out-of-order packets: {seq_num: data}
            client_addr = None
            
            while True:
                # Receive packet
                packet, addr = sock.recvfrom(4096)
                
                # Track client address for sending ACKs
                if client_addr is None:
                    client_addr = addr
                    ip, sender_port = addr
                    sender_filename = f"received_{ip.replace('.', '_')}_{sender_port}.jpg"
                    f = open(sender_filename, 'wb')
                    print(f"New transfer started from {addr}")
                    print(f"Saving to '{sender_filename}'")
                
                # Check if packet has at least 4 bytes for header
                if len(packet) < 4:
                    print(f"Received malformed packet. Ignoring.")
                    continue
                
                # Unpack header to get sequence number
                seq_num = struct.unpack('!I', packet[:4])[0]
                data = packet[4:]  
                
                # Check if this is EOF signal
                if len(data) == 0:
                    print(f"End-of-File signal received (seq #{seq_num})")
                    
                    # Checks if this is a duplicate EOF from recent transfer
                    if addr in last_eof_time and time.time() - last_eof_time[addr] < 2.0:
                        # Send ACK but don't process
                        ack = struct.pack('!I', seq_num)
                        sock.sendto(ack, addr)
                        print(f"Ignoring duplicate EOF (recent transfer)")
                        continue

                    # Send ACK for EOF
                    ack = struct.pack('!I', seq_num)
                    sock.sendto(ack, client_addr)
                    print(f"Sent ACK for EOF (seq #{seq_num})")
                    
                    # Close file and print summary
                    if f:
                        f.close()
                        print(f"File saved as '{sender_filename}'")
                        print(f"Total packets written: {expected_seq_num}")
                        last_eof_time[addr] = time.time()
                    break
                
                print(f"Received packet seq #{seq_num} ({len(data)} bytes)")
                
                # Send ACK immediately for this packet
                ack = struct.pack('!I', seq_num)
                sock.sendto(ack, client_addr)
                print(f"Sent ACK for seq #{seq_num}")
                
                if seq_num == expected_seq_num:
                    # 1. This is the packet we need next, Write it.
                    f.write(data)
                    print(f"Wrote packet #{seq_num} to file")
                    expected_seq_num += 1
                    
                    # 2. VITAL STEP: Check if the *next* packet(s) are already in buffer
                    while expected_seq_num in buffer:
                        buffered_data = buffer.pop(expected_seq_num)
                        f.write(buffered_data)
                        print(f"Wrote buffered packet #{expected_seq_num} to file")
                        expected_seq_num += 1
                
                elif seq_num > expected_seq_num:
                    # Packet arrived too early (out of order). Store it for later.
                    buffer[seq_num] = data
                    print(f"Packet #{seq_num} is out of order (expecting #{expected_seq_num}). Buffered.")
                    print(f"Current buffer size: {len(buffer)} packets")
                
                else:
                    # Packet is old (duplicate). Ignore it.
                    print(f"Packet #{seq_num} is a duplicate. Ignoring.")
                
    except KeyboardInterrupt:
        print("\n[!] Server stopped manually.")
    except Exception as e:
        print(f"[!] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        sock.close()
        print("[*] Server socket closed.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reliable UDP File Receiver")
    parser.add_argument("--port", type=int, default=12001, help="Port to listen on")
    parser.add_argument("--output", type=str, default="received_file.jpg", help="File path to save data (deprecated - auto-named)")
    args = parser.parse_args()

    try:
        run_server(args.port, args.output)
    except KeyboardInterrupt:
        print("\n[!] Server stopped manually.")
    except Exception as e:
        print(f"[!] Error: {e}")