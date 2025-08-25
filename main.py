### FILL IN YOUR ROOM ID & API KEY HERE
import json

# Charger le token et l'ID de room depuis config.json
with open("config.json") as f:
    config = json.load(f)

room_id = config["ROOM_ID"]
api_key = config["API_KEY"]


from highrise import BaseBot, __main__, CurrencyItem, Item, Position, AnchorPosition, SessionMetadata, User
from highrise.__main__ import BotDefinition
from asyncio import run as arun
from json import load, dump
import asyncio
import os


class Bot(BaseBot):
    def __init__(self):
        super().__init__()
        self.bot_id = None
        self.owner_id = None
        self.bot_status = False
        self.tip_data = {}
        self.load_tip_data()
        self.bot_position = None
        self.prison_position = None
        self.vip_position = None
        self.lobby_position = None
        self.prisoners = set()
        self.muted_users = set()
        self.vip_users = set()
        self.load_positions()  # chargement initial des positions

    # ---------------- Position persistence ----------------
    def load_positions(self):
        if os.path.exists("./data.json"):
            with open("./data.json", "r") as file:
                data = load(file)
                pos_data = data.get("positions", {})
                if "prison" in pos_data:
                    p = pos_data["prison"]
                    self.prison_position = Position(p["x"], p["y"], p["z"], p["facing"])
                if "vip" in pos_data:
                    v = pos_data["vip"]
                    self.vip_position = Position(v["x"], v["y"], v["z"], v["facing"])
                if "lobby" in pos_data:
                    l = pos_data["lobby"]
                    self.lobby_position = Position(l["x"], l["y"], l["z"], l["facing"])
                if "bot_position" in data:
                    b = data["bot_position"]
                    self.bot_position = Position(b["x"], b["y"], b["z"], b["facing"])
                if "vip_users" in data:
                    self.vip_users = set(data["vip_users"])

    def save_positions(self):
        data = {}
        if os.path.exists("./data.json"):
            with open("./data.json", "r") as file:
                data = load(file)
        if "positions" not in data:
            data["positions"] = {}

        if self.prison_position:
            data["positions"]["prison"] = {
                "x": self.prison_position.x,
                "y": self.prison_position.y,
                "z": self.prison_position.z,
                "facing": self.prison_position.facing
            }
        if self.vip_position:
            data["positions"]["vip"] = {
                "x": self.vip_position.x,
                "y": self.vip_position.y,
                "z": self.vip_position.z,
                "facing": self.vip_position.facing
            }
        if self.lobby_position:
            data["positions"]["lobby"] = {
                "x": self.lobby_position.x,
                "y": self.lobby_position.y,
                "z": self.lobby_position.z,
                "facing": self.lobby_position.facing
            }
        if self.bot_position:
            data["bot_position"] = {
                "x": self.bot_position.x,
                "y": self.bot_position.y,
                "z": self.bot_position.z,
                "facing": self.bot_position.facing
            }

        # Sauvegarde VIP users
        data["vip_users"] = list(self.vip_users)

        with open("./data.json", "w") as file:
            dump(data, file)

    # ---------------- Chat / Whisper ----------------
    async def on_chat(self, user: User, message: str) -> None:
        if user.id in self.muted_users:
            return
        print(f"{user.username} said: {message}")
        response = await self.command_handler(user.id, message)
        if response:
            try:
                await self.highrise.chat(response)
            except Exception as e:
                print(f"Chat Error: {e}")

    async def on_whisper(self, user: User, message: str) -> None:
        if user.id in self.muted_users:
            return
        print(f"{user.username} whispered: {message}")
        response = await self.command_handler(user.id, message)
        if response:
            try:
                await self.highrise.send_whisper(user.id, response)
            except Exception as e:
                print(f"Whisper Error: {e}")

    async def on_message(self, user_id: str, conversation_id: str, is_new_conversation: bool) -> None:
        conversation = await self.highrise.get_messages(conversation_id)
        message = conversation.messages[0].content
        response = await self.command_handler(user_id, message)
        if response:
            try:
                await self.highrise.send_message(conversation_id, response)
            except Exception as e:
                print(f"Messaging Error: {e}")

    # ---------------- Commands ----------------
    async def command_handler(self, user_id, message: str):
        command = message.lower().strip()
        moderators = ["ID_MODO_1", "ID_MODO_2", self.owner_id]

        # VIP peuvent utiliser !vip et !lobby sans être mod
        vip_access = user_id in self.vip_users or user_id == self.owner_id

        # --- TP utilisateur vers le modo ---
        if command.startswith("!tp "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            room_users = await self.highrise.get_room_users()
            caller_position = None
            target_user_id = None
            for room_user, pos in room_users.content:
                if room_user.id == user_id and isinstance(pos, Position):
                    caller_position = pos
                if room_user.username.lower() == username.lower():
                    target_user_id = room_user.id
            if not target_user_id or not caller_position:
                return f"User {username} not found or your position unknown."
            await self.highrise.teleport(target_user_id, caller_position)
            return f"{username} has been teleported to you."

        # --- Mute / Unmute ---
        elif command.startswith("!mute "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            room_users = await self.highrise.get_room_users()
            for room_user, _ in room_users.content:
                if room_user.username.lower() == username.lower():
                    self.muted_users.add(room_user.id)
                    return f"{username} has been muted."
            return f"User {username} not found."
        elif command.startswith("!unmute "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            room_users = await self.highrise.get_room_users()
            for room_user, _ in room_users.content:
                if room_user.username.lower() == username.lower():
                    self.muted_users.discard(room_user.id)
                    return f"{username} has been unmuted."
            return f"User {username} not found."

        # --- Prison ---
        elif command.startswith("!setprison"):
            if user_id not in moderators:
                return "You are not a moderator."
            room_users = await self.highrise.get_room_users()
            for room_user, pos in room_users.content:
                if room_user.id == user_id:
                    self.prison_position = pos
                    self.save_positions()
                    return "Prison position has been set."
            return "Your position could not be determined."
        elif command.startswith("!prison "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            if not self.prison_position:
                return "Prison position is not set. Use !setprison first."
            room_users = await self.highrise.get_room_users()
            for room_user, _ in room_users.content:
                if room_user.username.lower() == username.lower():
                    await self.highrise.teleport(room_user.id, self.prison_position)
                    self.prisoners.add(room_user.id)
                    return f"{username} has been sent to prison."
            return f"User {username} not found."
        elif command.startswith("!release "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            for room_user, _ in (await self.highrise.get_room_users()).content:
                if room_user.username.lower() == username.lower():
                    if room_user.id in self.prisoners:
                        self.prisoners.remove(room_user.id)
                        return f"{username} has been released from prison."
                    else:
                        return f"{username} is not in prison."
            return f"User {username} not found."

        # --- VIP / Lobby ---
        elif command.startswith("!setvip"):
            if user_id not in moderators:
                return "You are not a moderator."
            for room_user, pos in (await self.highrise.get_room_users()).content:
                if room_user.id == user_id and isinstance(pos, Position):
                    self.vip_position = pos
                    self.save_positions()
                    return "VIP position has been set."
            return "Your position could not be determined."
        elif command.startswith("!setlobby"):
            if user_id not in moderators:
                return "You are not a moderator."
            for room_user, pos in (await self.highrise.get_room_users()).content:
                if room_user.id == user_id and isinstance(pos, Position):
                    self.lobby_position = pos
                    self.save_positions()
                    return "Lobby position has been set."
            return "Your position could not be determined."
        elif command.startswith("!givevip "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            for room_user, _ in (await self.highrise.get_room_users()).content:
                if room_user.username.lower() == username.lower():
                    self.vip_users.add(room_user.id)
                    self.save_positions()
                    return f"{username} is now a VIP."
            return f"User {username} not found."
        elif command.startswith("!removevip "):
            if user_id not in moderators:
                return "You are not a moderator."
            username = command.split(" ", 1)[1].replace("@", "")
            for room_user, _ in (await self.highrise.get_room_users()).content:
                if room_user.username.lower() == username.lower():
                    self.vip_users.discard(room_user.id)
                    self.save_positions()
                    return f"{username} is no longer a VIP."
            return f"User {username} not found."

        # --- TP VIP / Lobby accès VIP ---
        elif command.startswith("!vip"):
            if not vip_access:
                return "You are not a VIP."
            if not self.vip_position:
                return "VIP position is not set."
            await self.highrise.teleport(user_id, self.vip_position)
            return "Teleported to VIP area."
        elif command.startswith("!lobby"):
            if not vip_access:
                return "You are not a VIP."
            if not self.lobby_position:
                return "Lobby position is not set."
            await self.highrise.teleport(user_id, self.lobby_position)
            return "Teleported to the lobby."

    # ---------------- Tip / Join / Leave ----------------
    async def on_tip(self, sender: User, receiver: User, tip: CurrencyItem | Item) -> None:
        if isinstance(tip, CurrencyItem):
            print(f"{sender.username} tipped {tip.amount}g -> {receiver.username}")
            if receiver.id == self.bot_id:
                if sender.id not in self.tip_data:
                    self.tip_data[sender.id] = {"username": sender.username, "total_tips": 0}
                self.tip_data[sender.id]["total_tips"] += tip.amount
                self.write_tip_data(sender, tip.amount)
                if tip.amount >= 500:
                    await self.highrise.chat(f"Thank you {sender.username} for the generous {tip.amount}g tip!")

    async def on_user_join(self, user: User, position: Position | AnchorPosition) -> None:
        print(f"{user.username} joined the room")
        if user.id in self.prisoners and self.prison_position:
            await self.highrise.teleport(user.id, self.prison_position)

    async def on_user_leave(self, user: User) -> None:
        print(f"{user.username} left the room")

    # ---------------- Bot start ----------------
    async def on_start(self, session_metadata: SessionMetadata) -> None:
        print("Bot Connected")
        self.bot_id = session_metadata.user_id
        self.owner_id = session_metadata.room_info.owner_id
        self.vip_users.add(self.owner_id)  # Fondatrice automatiquement VIP
        self.load_positions()
        if self.bot_position:
            await self.highrise.teleport(self.bot_id, self.bot_position)

    # ---------------- Tip data ----------------
    def write_tip_data(self, user: User, tip: int) -> None:
        with open("./data.json", "r+") as file:
            data = load(file)
            file.seek(0)
            if "users" not in data:
                data["users"] = {}
            user_data = data["users"].get(user.id, {"total_tips": 0, "username": user.username})
            user_data["total_tips"] += tip
            user_data["username"] = user.username
            data["users"][user.id] = user_data
            dump(data, file)
            file.truncate()

    def load_tip_data(self) -> None:
        if os.path.exists("./data.json"):
            with open("./data.json", "r") as file:
                data = load(file)
                self.tip_data = data.get("users", {})

    # ---------------- Run bot ----------------
    async def run_bot(self, room_id, api_key) -> None:
        asyncio.create_task(self.place_bot())
        definitions = [BotDefinition(self, room_id, api_key)]
        await __main__.main(definitions)

    async def place_bot(self):
        while self.bot_status is False:
            await asyncio.sleep(0.5)
        if self.bot_position:
            await self.highrise.teleport(self.bot_id, self.bot_position)


# ---------------- Create data file if missing ----------------
def data_file(filename: str, default_data: str = "{}") -> None:
    if not os.path.exists(filename):
        with open(filename, 'w') as file:
            file.write(default_data)

DEFAULT_DATA = '{"users": {}, "bot_position": {"x": 0, "y": 0, "z": 0, "facing": "FrontRight"}, "positions": {}, "vip_users": []}'
data_file("./data.json", DEFAULT_DATA)

if __name__ == "__main__":
    arun(Bot().run_bot(room_id, api_key))
