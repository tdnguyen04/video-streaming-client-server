from tkinter import *
from tkinter import messagebox
from PIL import Image, ImageTk
import socket, threading, sys, traceback, os

from RtpPacket import RtpPacket

import secrets

def generate_isn():
	"""
	Generates a cryptographically secure 32-bit integer
	to be used as the Initial Sequence Number (ISN).
	"""
	# The TCP sequence number is a 32-bit field.
	return secrets.randbits(32)

#import sys
#print(sys.executable)

CACHE_FILE_NAME = "cache-"
CACHE_FILE_EXT = ".jpg"

class Client:
	INIT = 0
	READY = 1
	PLAYING = 2
	state = INIT
	
	SETUP = 0
	PLAY = 1
	PAUSE = 2
	TEARDOWN = 3
	
	# Initiation..
	def __init__(self, master, serverAddr, serverPort, rtpPort, filename):
		self.master = master
		self.master.protocol("WM_DELETE_WINDOW", self.handler)
		self.createWidgets()
		self.serverAddr = serverAddr
		self.serverPort = int(serverPort)
		self.rtpPort = int(rtpPort)
		self.fileName = filename
		self.rtspSeq = 0
		self.sessionId = 0
		self.requestSent = -1
		self.teardownAcked = 0
		self.connectToServer()
		self.frameNbr = 0
		
	def createWidgets(self):
		"""Build GUI."""
		# Create Setup button
		self.setup = Button(self.master, width=20, padx=3, pady=3)
		self.setup["text"] = "Setup"
		self.setup["command"] = self.setupMovie
		self.setup.grid(row=1, column=0, padx=2, pady=2)
		
		# Create Play button		
		self.start = Button(self.master, width=20, padx=3, pady=3)
		self.start["text"] = "Play"
		self.start["command"] = self.playMovie
		self.start.grid(row=1, column=1, padx=2, pady=2)
		
		# Create Pause button			
		self.pause = Button(self.master, width=20, padx=3, pady=3)
		self.pause["text"] = "Pause"
		self.pause["command"] = self.pauseMovie
		self.pause.grid(row=1, column=2, padx=2, pady=2)
		
		# Create Teardown button
		self.teardown = Button(self.master, width=20, padx=3, pady=3)
		self.teardown["text"] = "Teardown"
		self.teardown["command"] =  self.exitClient
		self.teardown.grid(row=1, column=3, padx=2, pady=2)
		
		# Create a label to display the movie
		self.label = Label(self.master, height=19)
		self.label.grid(row=0, column=0, columnspan=4, sticky=W+E+N+S, padx=5, pady=5) 
	
	def setupMovie(self):
		"""Setup button handler."""
		if self.state == self.INIT:
			# print('Set up is coming')
			self.sendRtspRequest(self.SETUP)
	
	def exitClient(self):
		print('Exit client initiated')
		"""Teardown button handler."""
		self.sendRtspRequest(self.TEARDOWN)		
		self.master.destroy() # Close the gui window
		cache_file_path = CACHE_FILE_NAME + str(self.sessionId) + CACHE_FILE_EXT
		if os.path.exists(cache_file_path):
			os.remove(cache_file_path)  # Delete the cache image from video
			print("Cache file deleted:", cache_file_path)
		else:
			print("Cache file does not exist:", cache_file_path)
		#os.remove(CACHE_FILE_NAME + str(self.sessionId) + CACHE_FILE_EXT) # Delete the cache image from video


	def pauseMovie(self):
		"""Pause button handler."""
		# print('Pause is coming', self.state)
		if self.state == self.PLAYING:
			self.sendRtspRequest(self.PAUSE)
	
	def playMovie(self):
		"""Play button handler."""
		if self.state == self.READY:
			# Create a new thread to listen for RTP packets
			threading.Thread(target=self.listenRtp).start()
			self.playEvent = threading.Event()
			self.playEvent.clear()
			self.sendRtspRequest(self.PLAY)
	
	def listenRtp(self):		
		"""Listen for RTP packets."""
		while True:
			try:
				data = self.rtpSocket.recv(20480)
				if data:
					rtpPacket = RtpPacket()
					rtpPacket.decode(data)
					
					currFrameNbr = rtpPacket.seqNum()
					print("Current Seq Num: " + str(currFrameNbr))
										
					if currFrameNbr > self.frameNbr: # Discard the late packet
						self.frameNbr = currFrameNbr
						self.updateMovie(self.writeFrame(rtpPacket.getPayload()))
			except TimeoutError:
				print("xy: Timeout occurred while waiting for data on RTP socket")
				break
				# Handle the timeout error gracefully
			except OSError as e:
				if e.errno == 57:
					print("xy: Socket is not connected")
					break
			except:
				# Stop listening upon requesting PAUSE or TEARDOWN
				if self.playEvent.isSet(): 
					break
				
				# Upon receiving ACK for TEARDOWN request,
				# close the RTP socket
				if self.teardownAcked == 1:
					self.rtpSocket.shutdown(socket.SHUT_RDWR)
					self.rtpSocket.close()
					break
					
	def writeFrame(self, data):
		"""Write the received frame to a temp image file. Return the image file."""
		cachename = CACHE_FILE_NAME + str(self.sessionId) + CACHE_FILE_EXT
		file = open(cachename, "wb")
		file.write(data)
		file.close()
		
		return cachename
	
	def updateMovie(self, imageFile):
		"""Update the image file as video frame in the GUI."""
		photo = ImageTk.PhotoImage(Image.open(imageFile))
		self.label.configure(image = photo, height=288) 
		self.label.image = photo
		
	def connectToServer(self):
		"""Connect to the Server. Start a new RTSP/TCP session."""

		#Create a socket
		self.rtspSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
		try:
			#make a connection to the serverAddress and port number
			self.rtspSocket.connect((self.serverAddr, self.serverPort))
		except:
			messagebox.showwarning('Connection Failed', 'Connection to \'%s\' failed.' %self.serverAddr)
	
	def sendRtspRequest(self, requestCode):
		# print(requestCode, self.state)
		"""Send RTSP request to the server."""
		
		# Setup request
		if requestCode == self.SETUP and self.state == self.INIT:
				threading.Thread(target=self.recvRtspReply).start()
				# Update RTSP sequence number.
				self.rtspSeq += 1
				
				# Write the RTSP request to be sent.
				# Use the simplified URI and Transport format from the demo.
				request = f"SETUP {self.fileName} RTSP/1.0\r\n"
				request += f"CSeq: {self.rtspSeq}\r\n"
				request += f"Transport: RTP/UDP; client_port={self.rtpPort}\r\n" # Use RTP/UDP and single port
				
				# Keep track of the sent request.
				self.requestSent = self.SETUP
		
		# Play request
		elif requestCode == self.PLAY and self.state == self.READY:
				# Update RTSP sequence number.
				self.rtspSeq += 1
				
				# Write the RTSP request to be sent.
				request = f"PLAY {self.fileName} RTSP/1.0\r\n"
				request += f"CSeq: {self.rtspSeq}\r\n"
				request += f"Session: {self.sessionId}\r\n"
				
				# Keep track of the sent request.
				self.requestSent = self.PLAY
				
		# Pause request
		elif requestCode == self.PAUSE and self.state == self.PLAYING:
				print('Pause has come in')
				# Update RTSP sequence number.
				self.rtspSeq += 1
				
				# Write the RTSP request to be sent.
				request = f"PAUSE {self.fileName} RTSP/1.0\r\n"
				request += f"CSeq: {self.rtspSeq}\r\n"
				request += f"Session: {self.sessionId}\r\n"
				
				# Keep track of the sent request.
				self.requestSent = self.PAUSE
				
		# Teardown request
		elif requestCode == self.TEARDOWN and not self.state == self.INIT:
				# Update RTSP sequence number.
				self.rtspSeq += 1
				
				# Write the RTSP request to be sent.
				request = f"TEARDOWN {self.fileName} RTSP/1.0\r\n"
				request += f"CSeq: {self.rtspSeq}\r\n"
				request += f"Session: {self.sessionId}\r\n"
				
				# Keep track of the sent request.
				self.requestSent = self.TEARDOWN
		else:
				return
		
		# Send the RTSP request using rtspSocket.
		self.rtspSocket.send(request.encode('utf-8'))
				
		print('\nData sent:\n' + request)
	
	def recvRtspReply(self):
		"""Receive RTSP reply from the server."""
		while True:
			reply = self.rtspSocket.recv(1024).decode()
			print(reply)
			
			replyCode=reply.split(' ')[0]
			print("replycode is:", replyCode)
			if replyCode == '404':
				print("xy: the file does not exist on server\n")
				exit(0)
			elif replyCode == '500':
				print("xy: there is a connection problem\n")
				exit(0)
			elif reply: 
				self.parseRtspReply(reply)
			
			# Close the RTSP socket upon requesting Teardown
			if self.requestSent == self.TEARDOWN:
				try:
					if self.rtspSocket.fileno() != -1:  # Check if the socket is connected
						self.rtspSocket.shutdown(socket.SHUT_RDWR)
						self.rtspSocket.close()
				except OSError as e:
					print("Error:", e)
				print("Tear down")
				break
	
	def parseRtspReply(self, data):
		"""Parse the RTSP reply from the server."""
		lines = data.split('\n')
		seqNum = int(lines[1].split(' ')[1])
		
		# Process only if the server reply's sequence number is the same as the request's
		if seqNum == self.rtspSeq:
			session = int(lines[2].split(' ')[1])
			# New RTSP session ID
			if self.sessionId == 0:
				self.sessionId = session
			
			# Process only if the session ID is the same
			if self.sessionId == session:
				if int(lines[0].split(' ')[1]) == 200: 
					if self.requestSent == self.SETUP:
						# Update RTSP state.
						self.state = self.READY
						# Open RTP port.
						self.openRtpPort()
					elif self.requestSent == self.PLAY:
						self.state = self.PLAYING
					elif self.requestSent == self.PAUSE:
						self.state = self.READY
						# The play thread exits. A new thread is created on resume.
						self.playEvent.set()
					elif self.requestSent == self.TEARDOWN:
						self.state = self.INIT	
						# Flag the teardownAcked to close the socket.
						self.teardownAcked = 1 
	
	def openRtpPort(self):
		"""Open RTP socket binded to a specified port."""
		# Create a new datagram socket to receive RTP packets from the server
		self.rtpSocket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		# Set the timeout value of the socket to 0.5sec
		self.rtpSocket.settimeout(0.5)
		
		try:
			# Bind the socket to the address using the RTP port given by the client user
			self.rtpSocket.bind(('', self.rtpPort))
		except:
			messagebox.showwarning('Unable to Bind', 'Unable to bind PORT=%d' %self.rtpPort)

	def handler(self):
		"""Handler on explicitly closing the GUI window."""
		self.pauseMovie()
		if messagebox.askokcancel("Quit?", "Are you sure you want to quit?"):
			self.exitClient()
		else: # When the user presses cancel, resume playing.
			self.playMovie()
