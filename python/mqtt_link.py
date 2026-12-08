"""MQTT connection to the public broker: queues incoming commands, publishes replies."""

import queue

import paho.mqtt.client as mqtt
from arduino.app_utils import Logger

BROKER = "test.mosquitto.org"  # public, no login, so the professor can reach the robot
PORT = 1883
CMD_TOPIC = "ME193/q/daniel/cmd"
REPLY_TOPIC = "ME193/q/daniel/reply"

logger = Logger("dug-bot")
commands = queue.Queue()  # (source, text) pairs; main.py's loop takes them from here


def _on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        logger.warning(f"MQTT connect failed: {reason_code}")
    else:
        logger.info(f"MQTT connected to {BROKER}, subscribing to {CMD_TOPIC}")
        client.subscribe(CMD_TOPIC)  # (re)subscribe on every reconnect


def _on_message(client, userdata, msg):
    commands.put(("mqtt", msg.payload.decode(errors="replace")))


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = _on_connect
client.on_message = _on_message
client.connect_async(BROKER, PORT)  # retries in the background if the network isn't up yet
client.loop_start()


on_publish = None  # main.py sets this to show replies on the page


def publish(text):
    client.publish(REPLY_TOPIC, text, qos=1)  # qos 1 is queued if sent before the connection is up
    if on_publish:
        on_publish(text)
