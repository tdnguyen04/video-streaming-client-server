## How to Run the Application

The server must be running before the client is launched.

### 1. Start the Server

In a terminal with the `stream` environment activated, run the following command:

`python Server.py server_port`


-   **`server_port`**: The port number for the server to listen on (must be > 1024).

**Example:**
`python Server.py 5678`

---

### 2. Start the Client

Open a **new** terminal and activate the `stream` environment. Run the following command:

`python ClientLauncher.py <server_host> <server_port> <RTP_port> <video_file>`


-   **`server_host`**: The IP address or hostname of the server (e.g., `127.0.0.1` for local).
-   **`server_port`**: The port the server is listening on (must match the server).
-   **`RTP_port`**: The port the client will use to receive RTP video data.
-   **`video_file`**: The name of the video file to request (e.g., `movie.Mjpeg`).

**Example:**
`python ClientLauncher.py 127.0.0.1 5678 6666 movie.Mjpeg`


The client GUI will launch, and you can use the buttons (Setup, Play, Pause, Teardown) to control the video stream.