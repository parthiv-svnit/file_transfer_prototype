<h1>PC TO ANDROID</h1>
open the download folder (including this server.py)
open cmd at there
python server.py --dir "C:\Users\Parthiv Dave\Downloads\Quick Share" --port 8090
view PC's ip using 
ipconfig 
command at cmd (beside ipv4)
open phone browser
http://ip_address:8090

<h1>ANDROID TO PC</h1>
open termux
cd ~/storage/downloads
python server.py --dir ~/storage/downloads --port 8091
view phone's ip "settings->about phone->status information"
open pc browser
http://ip_address:8091

make sure sender has server.py in downloads
phone's hotspot recommended (5 GHz)
speed : 50-60 MB/s