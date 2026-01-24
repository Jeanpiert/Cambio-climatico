# -*- coding: utf-8 -*-

import random
import threading
import sounddevice as sd
import numpy as np
import scipy.io.wavfile as wav
import speech_recognition as sr
import pyttsx3
import queue
import pgzrun 
import time

# Configuración de pantalla
WIDTH = 640
HEIGHT = 360
TITLE = "Juego Geologo"

# ======================
# ESTADO
# ======================
game_state = "cinematic"

# ======================
# JUGADOR
# ======================
player_frames = [
    "geologo_0","geologo_1","geologo_2",
    "geologo_3","geologo_4","geologo_5","geologo_6"
]
player_frame = 0
player_timer = 0

player = Actor(player_frames[0], (200, 310))
player.vy = 0

ANIM_SPEED = 6
GRAVITY = 0.8
JUMP = -12
GROUND_Y = 310
PLAYER_SPEED = 4

# ======================
# EXCAVADORA
# ======================
excavadora_frames = ["excavadora_0","excavadora_1"]
excavadora = Actor(excavadora_frames[0], (40, 180))
exc_frame = 0
exc_timer = 0

# ======================
# ENEMIGOS
# ======================
enemies = []

def spawn_enemy():
    enemies.append(Actor("enemy_0", (WIDTH + 40, 320)))

def move_enemies():
    for e in enemies:
        e.x -= BG_SPEED + 2
    enemies[:] = [e for e in enemies if e.x > -40]

# ======================
# FONDO Y PLATAFORMAS
# ======================
bg_x = 0
BG_SPEED = 4
platforms = []
PLATFORM_Y = [220, 180]

def create_platform(x):
    platforms.append(Actor("platform", (x, random.choice(PLATFORM_Y))))

def move_platforms():
    for p in platforms:
        p.x -= BG_SPEED
    platforms[:] = [p for p in platforms if p.x > -64]

# ======================
# JUEGO Y QUIZ
# ======================
score = 0
cinematic_timer = 0

questions = [
    ("¿el petroleo es una energia no renovable?", "si"),
    ("¿el carbon contamina el medio ambiente?", "si"),
    ("¿la energia solar es no renovable?", "no"),
    ("¿el petroleo se encuentra dentro de las rocas?", "si"),
    ("¿el viento es una fuente de energia inagotable?", "si"),
    ("¿la gasolina se extrae del carbon?", "no"),
    ("¿el gas natural es una energia limpia al cien por cien?", "no"),
    ("¿la energia hidraulica usa el agua para generar luz?", "si"),
    ("¿los paneles solares funcionan de noche?", "no"),
    ("¿el uranio se usa para la energia nuclear?", "si"),
    ("¿el plastico se fabrica con petroleo?", "si"),
    ("¿el efecto invernadero es provocado por el CO2?", "si"),
    ("¿las energias renovables se acaban algun dia?", "no"),
    ("¿reciclar ayuda a reducir la contaminacion?", "si"),
    ("¿el cambio climatico es un invento?", "no"),
    ("¿podemos obtener energia del calor de la tierra?", "si"),
    ("¿el carbon es un combustible fosil?", "si")
]

current_question = None
waiting_answer = False
quiz_timer = 0 

# ======================
# VOZ (VERSIÓN BLINDADA)
# ======================
voice_queue = queue.Queue()

def voice_worker():
    while True:
        try:
            # 1. Esperamos a que llegue texto
            text = voice_queue.get()
            
            # 2. Creamos un motor NUEVO cada vez (Esto evita que se atasque)
            temp_engine = pyttsx3.init()
            temp_engine.setProperty("rate", 150)
            
            # 3. Hablamos
            temp_engine.say(text)
            temp_engine.runAndWait()
            
            # 4. Destruimos el motor explícitamente
            temp_engine.stop()
            del temp_engine
            
        except Exception as e:
            print(f"Error de voz recuperable: {e}")
            # Si falla, el bucle sigue y probará de nuevo en la siguiente

def speak_text(text):
    voice_queue.put(text)

# Iniciar hilo de voz
threading.Thread(target=voice_worker, daemon=True).start()

# ======================
# ESCUCHA
# ======================
def listen_voice():
    fs = 44100
    try:
        # Graba durante 3 segundos
        print("--- Grabando ---")
        audio = sd.rec(int(3 * fs), samplerate=fs, channels=1, dtype="int16")
        sd.wait()
        audio = audio.flatten()
        wav.write("answer.wav", fs, audio)
        print("--- Procesando ---")

        r = sr.Recognizer()
        with sr.AudioFile("answer.wav") as source:
            data = r.record(source)
            text = r.recognize_google(data, language="es-ES").lower()
            print(f"Has dicho: {text}")
            
            if "si" in text or "sí" in text or "claro" in text:
                return "si"
            if "no" in text:
                return "no"
            return text
    except Exception as e:
        print(f"No te entendí: {e}")
        return ""

# ======================
# RESET Y UPDATE
# ======================
def reset_game():
    global score, game_state, bg_x
    player.y = GROUND_Y
    player.x = 200
    player.vy = 0
    score = 0
    bg_x = 0
    platforms.clear()
    enemies.clear()
    game_state = "playing"

def update():
    global game_state, cinematic_timer, score

    if game_state == "game_over":
        if keyboard.space:
            reset_game()
        return

    if game_state == "cinematic":
        cinematic_timer += 1
        move_background()
        animate_player()
        animate_excavadora()
        if cinematic_timer > 120:
            game_state = "playing"

    elif game_state == "playing":
        move_background()
        player_physics()
        move_player()
        animate_player()
        animate_excavadora()

        if random.randint(0, 200) == 0:
            create_platform(WIDTH + 64)

        if random.randint(0, 120) == 0:
            spawn_enemy()

        move_platforms()
        move_enemies()

        score += 1

        for e in enemies:
            if e.colliderect(player):
                game_state = "game_over"

        if player.colliderect(excavadora):
            game_state = "game_over"

        if score % 500 == 0 and score != 0:
            start_quiz()
            game_state = "quiz"

    elif game_state == "quiz":
        handle_quiz()

# ======================
# FUNCIONES AUXILIARES
# ======================
def move_background():
    global bg_x
    bg_x -= BG_SPEED
    if bg_x <= -WIDTH:
        bg_x = 0

def player_physics():
    player.vy += GRAVITY
    player.y += player.vy

    if player.y >= GROUND_Y:
        player.y = GROUND_Y
        player.vy = 0

    for p in platforms:
        if player.colliderect(p) and player.vy >= 0:
            player.y = p.y - player.height // 2
            player.vy = 0

def move_player():
    if keyboard.a:
        player.x -= PLAYER_SPEED
    if keyboard.d:
        player.x += PLAYER_SPEED

    if keyboard.w and player.vy == 0:
        player.vy = JUMP

    player.x = max(player.width//2, min(WIDTH-player.width//2, player.x))

def animate_player():
    global player_frame, player_timer
    player_timer += 1
    if player_timer >= ANIM_SPEED:
        player_timer = 0
        player_frame = (player_frame + 1) % len(player_frames)
        player.image = player_frames[player_frame]

def animate_excavadora():
    global exc_frame, exc_timer
    exc_timer += 1
    if exc_timer >= 15:
        exc_timer = 0
        exc_frame = (exc_frame + 1) % len(excavadora_frames)
        excavadora.image = excavadora_frames[exc_frame]

# ======================
# LOGICA QUIZ
# ======================
def start_quiz():
    global current_question, waiting_answer, quiz_timer
    current_question = random.choice(questions)
    waiting_answer = True
    quiz_timer = 0
    speak_text(current_question[0])

def handle_quiz():
    global game_state, score, waiting_answer, quiz_timer

    if waiting_answer:
        quiz_timer += 1
        # Esperamos 3 segundos (180 frames) para asegurarnos 
        # que la voz termine antes de activar el micro
        if quiz_timer == 180: 
            answer = listen_voice()
            waiting_answer = False
            
            expected = current_question[1]
            if answer == expected:
                score += 200
                speak_text("Correcto")
            else:
                score -= 50
                speak_text("Incorrecto")

            game_state = "playing"

# ======================
# DRAW
# ======================
def draw():
    screen.clear()
    screen.blit("fondo_0", (bg_x, 0))
    screen.blit("fondo_0", (bg_x + WIDTH, 0))

    for p in platforms:
        p.draw()
    for e in enemies:
        e.draw()

    excavadora.draw()
    player.draw()

    screen.draw.text(f"Puntos: {score}", (10, 10), fontsize=20, color="white")

    if game_state == "quiz":
        screen.draw.text(
            current_question[0],
            center=(WIDTH//2, HEIGHT//2),
            fontsize=22,
            color="yellow",
            shadow=(1,1),
            scolor="black"
        )
        if quiz_timer > 120: # Muestra aviso cuando va a grabar
             screen.draw.text("PREPARANDO MICRO...", (WIDTH//2, HEIGHT//2 + 40), fontsize=18, color="orange")

    if game_state == "game_over":
        screen.draw.text(
            "GAME OVER\nPulsa ESPACIO",
            center=(WIDTH//2, HEIGHT//2),
            fontsize=30,
            color="red"
        )

# Ejecutar
pgzrun.go()