# This program was modified by [Ahmed Rahim] / [n01736422]

import socket
import argparse
import time
import os
import struct

CHUNK_SIZE = 4096
TIMEOUT = 0.1
MAX_RETRIES = 50

def run_client(target_ip, target_port, input_file):
    # 1. Create a UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(TIMEOUT) 
    server_address = (target_ip, target_port)

    print(f"[*] Sending file '{input_file}' to {target_ip}:{target_port}")

    if not os.path.exists(input_file):
        print(f"[!] Error: File '{input_file}' not found.")
        return

    try:
        with open(input_file, 'rb') as f:
            sequence_number = 0  # Start with sequence number 0
            
            while True:
                # Read a chunk of the file
                chunk = f.read(CHUNK_SIZE - 4)  # 4 bytes for header
                
                if not chunk:
                    # End of file reached
                    break

                # Create packet with header (sequence number) + data
                header = struct.pack('!I', sequence_number)  
                packet = header + chunk
                
                # Send packet and wait for ACK
                ack_received = False
                retries = 0
                
                while not ack_received and retries < MAX_RETRIES:
                    try:
                        # Send the packet
                        sock.sendto(packet, server_address)
                        print(f"Sent packet #{sequence_number} ({len(chunk)} bytes data) - Attempt {retries + 1}")
                        
                        # Wait for ACK
                        ack_data, addr = sock.recvfrom(1024)
                        
                        # Unpack ACK (should contain the sequence number)
                        ack_seq = struct.unpack('!I', ack_data)[0]
                        
                        if ack_seq == sequence_number:
                            print(f"ACK received for packet #{sequence_number}")
                            ack_received = True
                        else:
                            print(f"Wrong ACK received (expected {sequence_number}, got {ack_seq})")
                            retries += 1
                            
                    except socket.timeout:
                        print(f"Timeout waiting for ACK #{sequence_number}. Retrying....")
                        retries += 1
                
                if not ack_received:
                    print(f"Failed to receive ACK for packet #{sequence_number} after {MAX_RETRIES} retries. Cancelling.")
                    return
                
                # Move to next sequence number
                sequence_number += 1

        # Send End-of-File signal
        print("Sending End-of-File signal...")
        eof_header = struct.pack('!I', sequence_number)
        eof_packet = eof_header # No data, just header
        
        # Send EOF and wait for ACK
        ack_received = False
        retries = 0
        while not ack_received and retries < MAX_RETRIES:
            try:
                sock.sendto(eof_packet, server_address)
                print(f"Sent EOF signal (seq #{sequence_number}) - Attempt {retries + 1}")
                
                ack_data, addr = sock.recvfrom(1024)
                ack_seq = struct.unpack('!I', ack_data)[0]
                
                if ack_seq == sequence_number:
                    print(f"EOF ACK received")
                    ack_received = True
                else:
                    retries += 1
            except socket.timeout:
                print(f"Timeout waiting for EOF ACK. Retrying...")
                retries += 1
        
        print("[*] File transmission complete.")
        print(f"[*] Total packets sent: {sequence_number}")

    except Exception as e:
        print(f"[!] Error: {e}")
    finally:
        sock.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reliable UDP File Sender")
    parser.add_argument("--target_ip", type=str, default="127.0.0.1", help="Destination IP (Relay or Server)")
    parser.add_argument("--target_port", type=int, default=12000, help="Destination Port")
    parser.add_argument("--file", type=str, required=True, help="Path to file to send")
    args = parser.parse_args()

    run_client(args.target_ip, args.target_port, args.file)