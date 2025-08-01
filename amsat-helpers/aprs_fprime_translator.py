#!/usr/bin/env python3
"""
APRS to F Prime Component Interface
"""

import socket
import logging
import time
import re
from typing import Optional, Dict, Any

logging.basicConfig(level=logging.DEBUG, 
                   format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class APRSParser:
    
    def __init__(self):
        self.position_pattern = re.compile(r'=(\d{4}\.\d{2})([NS])\\(\d{5}\.\d{2})([EW])')
        self.battery_pattern = re.compile(r'BAT\s+([\d.]+)')
        self.temp_pattern = re.compile(r'BAT\s+[\d.]+\s+([-\d.]+)(?:\s*C?)')
    
    def parse_aprs_packet(self, raw_packet: bytes) -> Optional[Dict[str, Any]]:
        try:
            if len(raw_packet) <= 14:
                return None
                
            aprs_data = raw_packet[14:].decode('ascii', errors='ignore').strip()
            logger.info(f"APRS data: '{aprs_data}'")
            
            if '=' not in aprs_data:
                return None
            
            # Find position data
            eq_pos = aprs_data.find('=')
            if eq_pos > 0:
                aprs_data = aprs_data[eq_pos:]
            
            # Parse coordinates
            lat_deg = lon_deg = None
            pos_match = self.position_pattern.search(aprs_data)
            if pos_match:
                lat_dm = float(pos_match.group(1))
                lat_dir = pos_match.group(2)
                lon_dm = float(pos_match.group(3))
                lon_dir = pos_match.group(4)
                
                lat_deg = int(lat_dm / 100) + (lat_dm % 100) / 60.0
                if lat_dir == 'S':
                    lat_deg = -lat_deg
                    
                lon_deg = int(lon_dm / 100) + (lon_dm % 100) / 60.0
                if lon_dir == 'W':
                    lon_deg = -lon_deg
            
            # Parse battery
            battery_match = self.battery_pattern.search(aprs_data)
            battery = float(battery_match.group(1)) if battery_match else None
            
            # Parse temperature
            temperature = None
            temp_after_bat = re.search(r'BAT\s+[\d.]+\s+([-\d.]+)', aprs_data)
            if temp_after_bat:
                temperature = float(temp_after_bat.group(1))
                
            if temperature is None:
                temp_match = re.search(r'([-\d.]+)\s*C', aprs_data)
                if temp_match:
                    temperature = float(temp_match.group(1))
            
            return {
                'callsign': "AMSAT-11",
                'latitude': lat_deg,
                'longitude': lon_deg,
                'battery_voltage': battery,
                'temperature': temperature,
                'raw_data': aprs_data,
                'timestamp': time.time()
            }
            
        except Exception as e:
            logger.error(f"APRS parsing error: {e}")
            return None

class APRSComponentInterface:
    
    def __init__(self):
        self.parser = APRSParser()
        self.direwolf_socket = None
        
    def connect(self):
        try:
            self.direwolf_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.direwolf_socket.connect(('127.0.0.1', 8001))
            logger.info("Connected to Direwolf")
            return True
            
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False
    
    def decode_kiss_frame(self, data: bytes) -> Optional[bytes]:
        if len(data) < 3 or data[0] != 0xC0:
            return None
        
        end_idx = len(data)
        if data[-1] == 0xC0:
            end_idx = -1
        
        return data[2:end_idx]
    
    def send_to_component(self, telemetry: Dict[str, Any]):
        try:
            component_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            component_socket.settimeout(2.0)
            component_socket.connect(('127.0.0.1', 8080))
            
            # Build APRS command string
            cmd = "APRS_TLM"
            if telemetry['latitude'] is not None:
                cmd += f" LAT={telemetry['latitude']:.6f}"
            if telemetry['longitude'] is not None:
                cmd += f" LON={telemetry['longitude']:.6f}"
            if telemetry['battery_voltage'] is not None:
                cmd += f" BAT={telemetry['battery_voltage']:.1f}"
            if telemetry['temperature'] is not None:
                cmd += f" TEMP={telemetry['temperature']:.1f}"
            cmd += f" CALL={telemetry['callsign']}"
            
            component_socket.send(cmd.encode('ascii'))
            component_socket.close()
            
            logger.info(f"Sent to F Prime component: {cmd}")
            logger.info(f"   LAT: {telemetry['latitude']:.6f}" if telemetry['latitude'] else "   LAT: N/A")
            logger.info(f"   LON: {telemetry['longitude']:.6f}" if telemetry['longitude'] else "   LON: N/A")
            logger.info(f"   BAT: {telemetry['battery_voltage']:.1f}V" if telemetry['battery_voltage'] else "   BAT: N/A")
            logger.info(f"   TEMP: {telemetry['temperature']:.1f}C" if telemetry['temperature'] is not None else "   TEMP: N/A")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send to F Prime component: {e}")
            return False
    
    def run(self):
        if not self.connect():
            return
        
        logger.info("Starting APRS -> F Prime Component Interface...")
        logger.info("Waiting for APRS packets from Direwolf...")
        
        packet_count = 0
        success_count = 0
        
        try:
            while True:
                # Receive APRS data
                self.direwolf_socket.settimeout(1.0)
                try:
                    radio_data = self.direwolf_socket.recv(1024)
                    if radio_data:
                        packet_count += 1
                        logger.info(f"APRS packet #{packet_count}")
                        
                        payload = self.decode_kiss_frame(radio_data)
                        if payload:
                            telemetry = self.parser.parse_aprs_packet(payload)
                            if telemetry:
                                if self.send_to_component(telemetry):
                                    success_count += 1
                                    logger.info(f"Success rate: {success_count}/{packet_count}")
                                else:
                                    logger.warning(f"Failed to send packet #{packet_count}")
                            else:
                                logger.warning("Could not parse APRS data")
                        else:
                            logger.warning("Invalid KISS frame")
                            
                except socket.timeout:
                    # Normal timeout, continue loop
                    pass
                    
        except KeyboardInterrupt:
            logger.info("Stopping interface...")
            logger.info(f"Final stats: {success_count}/{packet_count} packets successfully forwarded")
        finally:
            if self.direwolf_socket:
                self.direwolf_socket.close()

def main():
    print("APRS to F Prime Component Interface")
    print("Make sure your F Prime deployment is running first!")
    
    interface = APRSComponentInterface()
    interface.run()

if __name__ == '__main__':
    main()