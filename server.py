from flask import Flask
from collections import deque
import serial
import sqlite3
from datetime import datetime
import threading

app = Flask(__name__)

ser = serial.Serial('COM4', 115200)

conn = sqlite3.connect('bunker.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS sensor_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gas INTEGER,
    light REAL,
    temperature REAL,
    humidity REAL,
    status TEXT,
    time TEXT
)
''')

conn.commit()

latest_data = {}

gas_history = deque(maxlen=5)
light_history = deque(maxlen=5)
temp_history = deque(maxlen=5)
humidity_history = deque(maxlen=5)

analysis_message = "System operating normally"

analysis_timer = 0

def read_serial():

    global latest_data
    global analysis_message
    global analysis_timer

    while True:

        try:

            line = ser.readline().decode().strip()

            parts = line.split(',')

            if len(parts) == 5:

                gas = int(parts[0])
                light = float(parts[1])
                temperature = float(parts[2])
                humidity = float(parts[3])
                status = parts[4]

                current_time = datetime.now().strftime("%H:%M:%S")

                

                gas_history.append(gas)
                light_history.append(light)
                temp_history.append(temperature)
                humidity_history.append(humidity)

                messages = []

                

                if len(gas_history) >= 5:

                    gas_growth = gas_history[-1] - gas_history[0]

                    if gas_growth > 150:

                        messages.append(
                            "Gas concentration is rapidly increasing"
                        )

                

                if len(temp_history) >= 5:

                    temp_growth = temp_history[-1] - temp_history[0]

                    if temp_growth > 4:

                        messages.append(
                            "Temperature is increasing"
                        )

                

                if len(humidity_history) >= 5:

                    hum_growth = humidity_history[-1] - humidity_history[0]

                    if hum_growth > 10:

                        messages.append(
                            "Humidity level is increasing"
                        )

                

                if len(light_history) >= 5:

                    light_drop = light_history[0] - light_history[-1]

                    if light_drop > 40:

                        messages.append(
                            "Light level is decreasing"
                        )

                

                if len(messages) > 0:

                    analysis_message = " | ".join(messages)

                    analysis_timer = 10

                else:

                    if analysis_timer > 0:

                        analysis_timer -= 1

                    else:

                        analysis_message = "System operating normally"

                

                latest_data = {
                    "gas": gas,
                    "light": light,
                    "temperature": temperature,
                    "humidity": humidity,
                    "status": status,
                    "time": current_time
                }

                

                cursor.execute('''
                INSERT INTO sensor_data
                (gas, light, temperature, humidity, status, time)
                VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    gas,
                    light,
                    temperature,
                    humidity,
                    status,
                    current_time
                ))

                conn.commit()

                

                cursor.execute('''
                DELETE FROM sensor_data
                WHERE id NOT IN (
                    SELECT id FROM sensor_data
                    ORDER BY id DESC
                    LIMIT 100
                )
                ''')

                conn.commit()

                print(latest_data)

        except Exception as e:

            print(e)

threading.Thread(target=read_serial, daemon=True).start()

@app.route('/')
def home():

    status = latest_data.get('status', 'NO DATA')

    color = "#4CAF50"

    warning = "System operating normally"

    if status == "WARNING":
        color = "#FFC107"
        warning = "Warning: parameters are approaching critical values"

    elif status == "DANGER":
        color = "#F44336"
        warning = "Danger: hazardous environmental conditions detected"

    html = f"""
    <html>

    <head>

        <meta http-equiv="refresh" content="2">

        <title>Bunker Monitoring System</title>

        <style>

            body {{
                background-color: #f4f6f9;
                font-family: Arial;
                margin: 0;
                padding: 0;
            }}

            .header {{
                background-color: #1f2937;
                color: white;
                padding: 20px;
                text-align: center;
                font-size: 32px;
            }}

            .container {{
                width: 900px;
                margin: auto;
                margin-top: 30px;
            }}

            .status {{
                background-color: {color};
                color: white;
                padding: 20px;
                border-radius: 15px;
                text-align: center;
                font-size: 28px;
                font-weight: bold;
            }}

            .cards {{
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 20px;
                margin-top: 25px;
            }}

            .card {{
                background-color: white;
                padding: 25px;
                border-radius: 15px;
                box-shadow: 0px 2px 10px rgba(0,0,0,0.1);
                font-size: 24px;
            }}

            .warning {{
                margin-top: 25px;
                background-color: white;
                padding: 20px;
                border-left: 8px solid {color};
                border-radius: 10px;
                font-size: 20px;
            }}

        </style>

    </head>

    <body>

        <div class="header">
            Bunker Monitoring System
        </div>

        <div class="container">

            <div class="status">
                STATUS: {status}
            </div>

            <div class="cards">

                <div class="card">
                    Gas Level<br><br>
                    <b>{latest_data.get('gas', '-')}</b>
                </div>

                <div class="card">
                    Light Level<br><br>
                    <b>{latest_data.get('light', '-')} lx</b>
                </div>

                <div class="card">
                    Temperature<br><br>
                    <b>{latest_data.get('temperature', '-')} °C</b>
                </div>

                <div class="card">
                    Humidity<br><br>
                    <b>{latest_data.get('humidity', '-')} %</b>
                </div>

            </div>

            <div class="warning">
                <b>System analysis:</b><br><br>
                {analysis_message}
            </div>

        </div>

    </body>

    </html>
    """

    return html

app.run(host='0.0.0.0', port=5000)