<h1>PC TO ANDROID</h1> <br>
open the download folder (including this server.py) <br>
open cmd at there <br>
python server.py --dir "C:\Users\Parthiv Dave\Downloads\Quick Share" --port 8090 <br>
view PC's ip using <br>
ipconfig <br>
command at cmd (beside ipv4) <br>
open phone browser <br>
http://ip_address:8090 <br>
<br>
<h1>ANDROID TO PC</h1> <br>
open termux <br>
cd ~/storage/downloads <br>
python server.py --dir ~/storage/downloads --port 8091 <br>
view phone's ip "settings->about phone->status information" <br>
open pc browser <br>
http://ip_address:8091 <br>
<br>
make sure sender has server.py in downloads <br>
phone's hotspot recommended (5 GHz) <br>
speed : 50-60 MB/s <br>