/* Launcher de FIFA 13 Históricos: pantalla completa antes del juego, manejable con mando (modo juego de Steam).
 *
 *   fifa13-launcher [--ventana] [--segundos N] -- <comando del motor...>
 *
 * Corre "<motor> comprobar" y, si el usuario elige actualizar, "<motor> actualizar". El motor contesta por stdout,
 * una orden por línea:
 *   LOCAL <v>   REMOTO <v>   NOVEDAD <texto>   TAMANO <bytes>
 *   ALDIA | NUEVA | SINRED | ERROR <texto>            (fin de "comprobar")
 *   PROGRESO <0-100> <texto>   LISTO   ERROR <texto>  (durante "actualizar")
 * Siempre termina con código 0: después de él, Lutris abre el juego pase lo que pase.
 * En Windows no hay Lutris: sin "--", usa <base>/bin/python/python.exe con motor.py (base = la carpeta de arriba de la del .exe) y al
 * terminar abre él mismo el juego de <base>/config/juego y espera a que se cierre (para que Steam lo vea abierto).
 *
 * SDL2 se carga con dlopen (Bazzite/SteamOS lo traen): si falta, sale enseguida y el juego abre igual.
 * Las letras vienen en fuente_atlas.h (armar_fuente.py), así que no hace falta SDL_ttf.
 */
#define _GNU_SOURCE
#ifdef _WIN32
#define __USE_MINGW_ANSI_STDIO 1
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <shellapi.h>
#undef CreateWindow          /* macro de windows.h: choca con S.CreateWindow */
#else
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#endif
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "fuente_atlas.h"

/* ------------------------------------------------------------------ SDL2 mínimo (ABI estable de SDL 2.x) */
typedef struct { int x, y, w, h; } Rect;
typedef union { uint32_t type; uint8_t raw[56]; } Evento;
#define INIT_VIDEO 0x20u
#define INIT_JOYSTICK 0x200u
#define INIT_GAMECONTROLLER 0x2000u
#define INIT_EVENTS 0x4000u
#define WINPOS_CENTRADO 0x2FFF0000
#define WIN_FULLSCREEN_DESKTOP 0x1001u
#define WIN_RESIZABLE 0x20u
#define WIN_ALLOW_HIGHDPI 0x2000u
#define REND_ACCELERATED 2u
#define REND_VSYNC 4u
#define PIXEL_ARGB8888 0x16362004u
#define BLEND 1
#define EV_QUIT 0x100
#define EV_KEYDOWN 0x300
#define EV_MOUSEDOWN 0x401
#define EV_JOYBUTTONDOWN 0x603
#define EV_JOYADDED 0x605
#define EV_CBUTTONDOWN 0x650
#define EV_CADDED 0x653
#define EV_FINGERDOWN 0x700

static struct {
    int (*Init)(uint32_t);
    void (*Quit)(void);
    const char *(*GetError)(void);
    int (*SetHint)(const char *, const char *);
    void *(*CreateWindow)(const char *, int, int, int, int, uint32_t);
    void *(*CreateRenderer)(void *, int, uint32_t);
    int (*GetRendererOutputSize)(void *, int *, int *);
    int (*SetRenderDrawColor)(void *, uint8_t, uint8_t, uint8_t, uint8_t);
    int (*SetRenderDrawBlendMode)(void *, int);
    int (*RenderClear)(void *);
    int (*RenderFillRect)(void *, const Rect *);
    void (*RenderPresent)(void *);
    void *(*CreateTexture)(void *, uint32_t, int, int, int);
    int (*UpdateTexture)(void *, const Rect *, const void *, int);
    int (*SetTextureBlendMode)(void *, int);
    int (*SetTextureColorMod)(void *, uint8_t, uint8_t, uint8_t);
    int (*SetTextureAlphaMod)(void *, uint8_t);
    int (*RenderCopy)(void *, void *, const Rect *, const Rect *);
    int (*PollEvent)(Evento *);
    int (*NumJoysticks)(void);
    int (*IsGameController)(int);
    void *(*GameControllerOpen)(int);
    void *(*JoystickOpen)(int);
    void (*Delay)(uint32_t);
    int (*ShowCursor)(int);
    void (*DestroyRenderer)(void *);
    void (*DestroyWindow)(void *);
} S;

static int cargar_sdl(void) {
#ifdef _WIN32
    HMODULE h = LoadLibraryA("SDL2.dll");       /* al lado del .exe */
#define BUSCAR(n) (void *)GetProcAddress(h, n)
#else
    void *h = dlopen("libSDL2-2.0.so.0", RTLD_NOW);
#define BUSCAR(n) dlsym(h, n)
#endif
    if (!h) return 0;
#ifdef _WIN32
    void (*listo)(void) = (void (*)(void))GetProcAddress(h, "SDL_SetMainReady");
    if (listo) listo();
#endif
#define F(campo, nombre) if (!(*(void **)&S.campo = BUSCAR("SDL_" nombre))) return 0;
    F(Init, "Init") F(Quit, "Quit") F(GetError, "GetError") F(SetHint, "SetHint")
    F(CreateWindow, "CreateWindow") F(CreateRenderer, "CreateRenderer")
    F(GetRendererOutputSize, "GetRendererOutputSize") F(SetRenderDrawColor, "SetRenderDrawColor")
    F(SetRenderDrawBlendMode, "SetRenderDrawBlendMode") F(RenderClear, "RenderClear")
    F(RenderFillRect, "RenderFillRect") F(RenderPresent, "RenderPresent") F(CreateTexture, "CreateTexture")
    F(UpdateTexture, "UpdateTexture") F(SetTextureBlendMode, "SetTextureBlendMode")
    F(SetTextureColorMod, "SetTextureColorMod") F(SetTextureAlphaMod, "SetTextureAlphaMod")
    F(RenderCopy, "RenderCopy") F(PollEvent, "PollEvent") F(NumJoysticks, "NumJoysticks")
    F(IsGameController, "IsGameController") F(GameControllerOpen, "GameControllerOpen")
    F(JoystickOpen, "JoystickOpen") F(Delay, "Delay") F(ShowCursor, "ShowCursor")
    F(DestroyRenderer, "DestroyRenderer") F(DestroyWindow, "DestroyWindow")
#undef F
    return 1;
}

static uint32_t ev_u32(const Evento *e, int off) { uint32_t v; memcpy(&v, e->raw + off, 4); return v; }

/* ------------------------------------------------------------------ estado */
enum { BUSCANDO, ALDIA, NUEVA, ACTUALIZANDO, LISTO, FALLO, SINRED };
static int estado = BUSCANDO;
static char v_local[64] = "?", v_remoto[64] = "", texto_error[256] = "", texto_progreso[128] = "Preparando...";
static char novedades[10][200];
static int n_novedades = 0, progreso = 0;
static long long tamano = -1;
static double t_estado = 0;   /* cuándo se entró al estado actual */
static int hay_controller = 0;

#ifdef _WIN32
static double ahora(void) { return GetTickCount64() / 1000.0; }
#else
static double ahora(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
#endif
static void cambiar(int e) { estado = e; t_estado = ahora(); }

/* ------------------------------------------------------------------ motor (proceso hijo, lectura sin bloquear) */
static char motor_buf[4096];
static size_t motor_len = 0;

#ifdef _WIN32
static wchar_t base[1024];                      /* C:\Users\...\AppData\Local\fifa13-historicos */
static HANDLE motor_proc = NULL, motor_tubo = NULL;

static void motor_lanzar(const char *orden) {
    wchar_t cmd[2600];
    swprintf(cmd, 2600, L"\"%ls\\bin\\python\\python.exe\" -X utf8 \"%ls\\bin\\motor.py\" %hs", base, base, orden);
    SECURITY_ATTRIBUTES sa = {sizeof sa, NULL, TRUE};
    HANDLE w, nul = CreateFileW(L"NUL", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_EXISTING, 0, NULL);
    if (!CreatePipe(&motor_tubo, &w, &sa, 0)) { motor_tubo = NULL; return; }
    SetHandleInformation(motor_tubo, HANDLE_FLAG_INHERIT, 0);
    STARTUPINFOW si = {.cb = sizeof si, .dwFlags = STARTF_USESTDHANDLES, .hStdInput = nul, .hStdOutput = w, .hStdError = nul};
    PROCESS_INFORMATION pi;
    motor_len = 0;
    if (CreateProcessW(NULL, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, base, &si, &pi)) {
        CloseHandle(pi.hThread); motor_proc = pi.hProcess;
    } else fprintf(stderr, "launcher: no se pudo abrir el motor (%lu)\n", GetLastError());
    CloseHandle(w); CloseHandle(nul);           /* si no abrió, la lectura ve el final enseguida y muestra el error */
}

static int motor_abierto(void) { return motor_tubo != NULL; }
static int motor_vivo(void) { return motor_proc != NULL; }
/* >0 bytes, 0 = terminó, -1 = nada por ahora */
static int motor_bytes(char *dst, size_t n) {
    DWORD hay = 0, leidos = 0;
    if (!PeekNamedPipe(motor_tubo, NULL, 0, NULL, &hay, NULL)) return 0;
    if (!hay) return -1;
    return ReadFile(motor_tubo, dst, hay < n ? hay : (DWORD)n, &leidos, NULL) ? (int)leidos : 0;
}
static void motor_esperar(void) { WaitForSingleObject(motor_proc, INFINITE); CloseHandle(motor_proc); motor_proc = NULL; }
static void motor_cerrar(void) { CloseHandle(motor_tubo); motor_tubo = NULL; if (motor_proc) motor_esperar(); }
static void motor_cortar(void) { TerminateProcess(motor_proc, 1); }
#else
static char **motor_cmd;
static int motor_n;
static pid_t motor_pid = -1;
static int motor_fd = -1;

static void motor_lanzar(const char *orden) {
    int p[2];
    if (pipe(p) != 0) return;
    pid_t pid = fork();
    if (pid == 0) {
        dup2(p[1], 1);
        close(p[0]); close(p[1]);
        char **argv = calloc(motor_n + 2, sizeof(char *));
        for (int i = 0; i < motor_n; i++) argv[i] = motor_cmd[i];
        argv[motor_n] = (char *)orden;
        execvp(argv[0], argv);
        printf("ERROR no se pudo abrir el motor (%s)\n", strerror(errno));
        _exit(1);
    }
    close(p[1]);
    fcntl(p[0], F_SETFL, O_NONBLOCK);
    motor_pid = pid; motor_fd = p[0]; motor_len = 0;
}

static int motor_abierto(void) { return motor_fd >= 0; }
static int motor_vivo(void) { return motor_pid > 0; }
static int motor_bytes(char *dst, size_t n) { return (int)read(motor_fd, dst, n); }
static void motor_esperar(void) { int st; waitpid(motor_pid, &st, 0); motor_pid = -1; }
static void motor_cerrar(void) { close(motor_fd); motor_fd = -1; motor_esperar(); }
static void motor_cortar(void) { kill(motor_pid, SIGTERM); }
#endif

static void copiar(char *dst, size_t n, const char *src) { snprintf(dst, n, "%s", src); }

static void motor_linea(char *l) {
    size_t n = strlen(l);
    if (n && l[n - 1] == '\r') l[n - 1] = 0;       /* Python en Windows termina las líneas con \r\n */
    if (!strncmp(l, "LOCAL ", 6)) copiar(v_local, sizeof v_local, l + 6);
    else if (!strncmp(l, "REMOTO ", 7)) copiar(v_remoto, sizeof v_remoto, l + 7);
    else if (!strncmp(l, "NOVEDAD ", 8) && n_novedades < 10) copiar(novedades[n_novedades++], 200, l + 8);
    else if (!strncmp(l, "TAMANO ", 7)) tamano = atoll(l + 7);
    else if (!strcmp(l, "ALDIA")) cambiar(ALDIA);
    else if (!strcmp(l, "NUEVA")) cambiar(NUEVA);
    else if (!strcmp(l, "SINRED")) cambiar(SINRED);
    else if (!strcmp(l, "LISTO")) cambiar(LISTO);
    else if (!strncmp(l, "ERROR", 5)) { copiar(texto_error, sizeof texto_error, l[5] ? l + 6 : "error desconocido"); cambiar(FALLO); }
    else if (!strncmp(l, "PROGRESO ", 9)) {
        char *fin;
        long p = strtol(l + 9, &fin, 10);
        if (p >= 0 && p <= 100) progreso = (int)p;
        while (*fin == ' ') fin++;
        if (*fin) copiar(texto_progreso, sizeof texto_progreso, fin);
    }
}

static void motor_leer(void) {
    if (!motor_abierto()) return;
    for (;;) {
        int n = motor_bytes(motor_buf + motor_len, sizeof motor_buf - 1 - motor_len);
        if (n > 0) {
            motor_len += n;
            char *ini = motor_buf, *nl;
            while ((nl = memchr(ini, '\n', motor_buf + motor_len - ini))) {
                *nl = 0;
                motor_linea(ini);
                ini = nl + 1;
            }
            motor_len -= ini - motor_buf;
            memmove(motor_buf, ini, motor_len);
            if (motor_len == sizeof motor_buf - 1) motor_len = 0;   /* línea absurda: se descarta */
            continue;
        }
        if (n == 0) {   /* el motor terminó */
            motor_cerrar();
            if (estado == BUSCANDO) { copiar(texto_error, sizeof texto_error, "el motor terminó sin contestar"); cambiar(FALLO); }
            if (estado == ACTUALIZANDO) { copiar(texto_error, sizeof texto_error, "la actualización se cortó"); cambiar(FALLO); }
        }
        return;   /* EAGAIN: nada más por ahora */
    }
}

/* ------------------------------------------------------------------ dibujo */
static void *ren, *atlas;
static int W, H;
static double U;   /* 1 unidad = 1 px en 1080p */

static const Glifo *glifo(int estilo, unsigned cp) {
    for (size_t i = 0; i < sizeof GLIFOS / sizeof *GLIFOS; i++)
        if (GLIFOS[i].estilo == estilo && GLIFOS[i].cp == cp) return &GLIFOS[i];
    return cp == '?' ? NULL : glifo(estilo, '?');
}

static unsigned utf8(const char **s) {
    const unsigned char *p = (const unsigned char *)*s;
    unsigned c = *p++;
    if (c >= 0xF0 && p[0] && p[1] && p[2]) { c = ((c & 7) << 18) | ((p[0] & 63) << 12) | ((p[1] & 63) << 6) | (p[2] & 63); p += 3; }
    else if (c >= 0xE0 && p[0] && p[1]) { c = ((c & 15) << 12) | ((p[0] & 63) << 6) | (p[1] & 63); p += 2; }
    else if (c >= 0xC0 && p[0]) { c = ((c & 31) << 6) | (p[0] & 63); p += 1; }
    *s = (const char *)p;
    return c;
}

static double ancho_texto(const char *s, int estilo, double alto) {
    double esc = alto / FUENTE_TAM, x = 0;
    while (*s) { const Glifo *g = glifo(estilo, utf8(&s)); if (g) x += g->avance64 / 64.0 * esc; }
    return x;
}

/* alto = tamaño de letra en px de pantalla; y = línea de arriba del texto; alin: 0 izq, 1 centro, 2 der */
static void texto(const char *s, double x, double y, double alto, int estilo, uint32_t rgb, int alin, uint8_t alfa) {
    double esc = alto / FUENTE_TAM;
    if (alin == 1) x -= ancho_texto(s, estilo, alto) / 2;
    if (alin == 2) x -= ancho_texto(s, estilo, alto);
    S.SetTextureColorMod(atlas, rgb >> 16, (rgb >> 8) & 255, rgb & 255);
    S.SetTextureAlphaMod(atlas, alfa);
    double base = y + FUENTE_ASC * esc;
    while (*s) {
        const Glifo *g = glifo(estilo, utf8(&s));
        if (!g) continue;
        if (g->w && g->h) {
            Rect src = {g->x, g->y, g->w, g->h};
            Rect dst = {(int)(x + g->dx * esc), (int)(base + g->dy * esc), (int)(g->w * esc + 0.999), (int)(g->h * esc + 0.999)};
            S.RenderCopy(ren, atlas, &src, &dst);
        }
        x += g->avance64 / 64.0 * esc;
    }
}

static void caja(double x, double y, double w, double h, uint32_t rgb, uint8_t a) {
    Rect r = {(int)x, (int)y, (int)(w + 0.5), (int)(h + 0.5)};
    S.SetRenderDrawColor(ren, rgb >> 16, (rgb >> 8) & 255, rgb & 255, a);
    S.RenderFillRect(ren, &r);
}

static void circulo(double cx, double cy, double r, uint32_t rgb) {
    S.SetRenderDrawColor(ren, rgb >> 16, (rgb >> 8) & 255, rgb & 255, 255);
    for (int dy = (int)-r; dy <= (int)r; dy++) {
        double dx = r * r - dy * dy; dx = dx > 0 ? __builtin_sqrt(dx) : 0;
        Rect l = {(int)(cx - dx), (int)(cy + dy), (int)(2 * dx), 1};
        S.RenderFillRect(ren, &l);
    }
}

/* botón tipo "(A) Actualizar"; devuelve el ancho dibujado */
static double boton(double x, double y, const char *letra, uint32_t color, const char *rotulo) {
    double r = 26 * U;
    circulo(x + r, y + r, r, color);
    texto(letra, x + r, y + r - 19 * U, 36 * U, 1, 0xFFFFFF, 1, 255);
    texto(rotulo, x + 2 * r + 16 * U, y + r - 21 * U, 38 * U, 0, 0xFFFFFF, 0, 255);
    return 2 * r + 16 * U + ancho_texto(rotulo, 0, 38 * U);
}

static void fondo(void) {
    /* pasto oscuro a franjas */
    for (int i = 0; i < 12; i++)
        caja(0, H * i / 12.0, W, H / 12.0 + 1, i % 2 ? 0x0C2A18 : 0x0E3020, 255);
    caja(0, 0, W, H, 0x000000, 110);
    caja(W * 0.5 - 2 * U, 0, 4 * U, H, 0xFFFFFF, 14);   /* línea de mitad de cancha */
}

static void dibujar(void) {
    S.GetRendererOutputSize(ren, &W, &H);
    U = H / 1080.0;
    if (W / 1920.0 < U) U = W / 1920.0;
    double cx = W / 2.0, t = ahora() - t_estado;
    char linea[256];
    fondo();
    texto("FIFA 13 Históricos", cx, H * 0.12, 92 * U, 1, 0xFFFFFF, 1, 255);
    snprintf(linea, sizeof linea, "Versión instalada: %s", strcmp(v_local, "?") ? v_local : "sin registrar");
    texto(linea, cx, H * 0.12 + 120 * U, 36 * U, 0, 0xB8D8C0, 1, 255);
    double y = H * 0.40;
    double by = H - 140 * U;
    switch (estado) {
    case BUSCANDO: {
        int puntos = (int)(t * 3) % 4;
        snprintf(linea, sizeof linea, "Buscando actualizaciones%.*s", puntos, "...");
        texto(linea, cx - ancho_texto("Buscando actualizaciones...", 0, 52 * U) / 2, y, 52 * U, 0, 0xFFFFFF, 0, 255);
        boton(cx - 160 * U, by, "B", 0xC0392B, "Jugar ya");
        break;
    }
    case ALDIA: case SINRED: {
        int quedan = 3 - (int)t; if (quedan < 1) quedan = 1;
        texto(estado == ALDIA ? "Tenés la última versión" : "Sin conexión: se abre la versión que tenés",
              cx, y, 56 * U, 1, estado == ALDIA ? 0x7CE38B : 0xF5C26B, 1, 255);
        snprintf(linea, sizeof linea, "El juego arranca en %d...", quedan);
        texto(linea, cx, y + 100 * U, 42 * U, 0, 0xFFFFFF, 1, 220);
        boton(cx - 160 * U, by, "A", 0x27AE60, "Jugar ahora");
        break;
    }
    case NUEVA: {
        snprintf(linea, sizeof linea, "Hay una versión nueva: %s", v_remoto);
        texto(linea, cx, H * 0.30, 60 * U, 1, 0x7CE38B, 1, 255);
        if (tamano >= 0) {
            if (tamano < 1 << 20) snprintf(linea, sizeof linea, "Descarga: menos de 1 MB");
            else if (tamano < 1LL << 30) snprintf(linea, sizeof linea, "Descarga: %lld MB", tamano >> 20);
            else snprintf(linea, sizeof linea, "Descarga: %.1f GB", tamano / (double)(1LL << 30));
            texto(linea, cx, H * 0.30 + 84 * U, 36 * U, 0, 0xB8D8C0, 1, 255);
        }
        double ny = H * 0.30 + 170 * U;
        if (n_novedades) texto("Qué trae:", W * 0.22, ny, 40 * U, 1, 0xFFFFFF, 0, 255);
        for (int i = 0; i < n_novedades && ny + (i + 2) * 56 * U < by - 30 * U; i++) {
            texto("•", W * 0.22, ny + (i + 1) * 56 * U, 38 * U, 0, 0x7CE38B, 0, 255);
            texto(novedades[i], W * 0.22 + 40 * U, ny + (i + 1) * 56 * U, 38 * U, 0, 0xFFFFFF, 0, 255);
        }
        double wa = 52 * U + 16 * U + ancho_texto("Actualizar", 0, 38 * U);
        double wb = 52 * U + 16 * U + ancho_texto("Jugar sin actualizar", 0, 38 * U);
        double x0 = cx - (wa + 90 * U + wb) / 2;
        boton(x0, by, "A", 0x27AE60, "Actualizar");
        boton(x0 + wa + 90 * U, by, "B", 0xC0392B, "Jugar sin actualizar");
        break;
    }
    case ACTUALIZANDO: {
        snprintf(linea, sizeof linea, "Actualizando a %s", v_remoto);
        texto(linea, cx, y - 40 * U, 56 * U, 1, 0xFFFFFF, 1, 255);
        double bw = W * 0.6, bh = 34 * U, bx = cx - bw / 2, byy = y + 70 * U;
        caja(bx, byy, bw, bh, 0xFFFFFF, 40);
        caja(bx, byy, bw * progreso / 100.0, bh, 0x27AE60, 255);
        snprintf(linea, sizeof linea, "%s  %d %%", texto_progreso, progreso);
        texto(linea, cx, byy + 60 * U, 36 * U, 0, 0xDDEEDD, 1, 255);
        texto("No apagues la PC: tarda un poco", cx, by + 6 * U, 32 * U, 0, 0x9BB5A0, 1, 255);
        break;
    }
    case LISTO:
        snprintf(linea, sizeof linea, "¡Listo! Ya tenés la %s", v_remoto[0] ? v_remoto : v_local);
        texto(linea, cx, y, 60 * U, 1, 0x7CE38B, 1, 255);
        texto("Abriendo el juego...", cx, y + 100 * U, 42 * U, 0, 0xFFFFFF, 1, 220);
        break;
    case FALLO:
        texto("No se pudo actualizar", cx, y - 20 * U, 60 * U, 1, 0xF5866B, 1, 255);
        texto(texto_error, cx, y + 80 * U, 34 * U, 0, 0xFFFFFF, 1, 230);
        texto("Se abre la versión que tenés. Probá de nuevo la próxima vez.", cx, y + 140 * U, 34 * U, 0, 0xB8D8C0, 1, 230);
        boton(cx - 160 * U, by, "A", 0x27AE60, "Jugar");
        break;
    }
    S.RenderPresent(ren);
}

/* ------------------------------------------------------------------ main */
enum { NADA, ACEPTAR, VOLVER };

static int boton_de_evento(const Evento *e) {
    switch (e->type) {
    case EV_CBUTTONDOWN: {
        uint8_t b = e->raw[12];
        if (b == 0 || b == 6) return ACEPTAR;            /* A, Start */
        if (b == 1 || b == 4) return VOLVER;             /* B, Back */
        return NADA;
    }
    case EV_KEYDOWN: {
        int32_t sym; memcpy(&sym, e->raw + 20, 4);
        if (sym == 13 || sym == 32 || sym == 0x40000058) return ACEPTAR;   /* Enter, espacio, Enter del teclado numérico */
        if (sym == 27 || sym == 8) return VOLVER;                          /* Esc, Retroceso */
        return NADA;
    }
    default:
        return NADA;
    }
}

static int launcher(int argc, char **argv) {
    int ventana = 0, i = 1;
    for (; i < argc; i++) {
        if (!strcmp(argv[i], "--ventana")) ventana = 1;
        else if (!strcmp(argv[i], "--")) { i++; break; }
        else break;
    }
#ifndef _WIN32
    if (i >= argc) { fprintf(stderr, "uso: fifa13-launcher [--ventana] -- <motor...>\n"); return 0; }
    motor_cmd = argv + i; motor_n = argc - i;
    signal(SIGPIPE, SIG_IGN);
#endif

    if (!cargar_sdl()) { fprintf(stderr, "launcher: sin SDL2, se abre el juego directamente\n"); return 0; }
    S.SetHint("SDL_RENDER_SCALE_QUALITY", "1");
    S.SetHint("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2");
    S.SetHint("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1");
    S.SetHint("SDL_VIDEO_X11_NET_WM_BYPASS_COMPOSITOR", "0");
    if (S.Init(INIT_VIDEO | INIT_JOYSTICK | INIT_GAMECONTROLLER | INIT_EVENTS) != 0) {
        fprintf(stderr, "launcher: SDL_Init: %s\n", S.GetError()); return 0;
    }
    void *win = S.CreateWindow("FIFA 13 Históricos", WINPOS_CENTRADO, WINPOS_CENTRADO, ventana ? 1280 : 0, ventana ? 720 : 0,
                               (ventana ? WIN_RESIZABLE : WIN_FULLSCREEN_DESKTOP) | WIN_ALLOW_HIGHDPI);
    if (!win) { fprintf(stderr, "launcher: ventana: %s\n", S.GetError()); S.Quit(); return 0; }
    ren = S.CreateRenderer(win, -1, REND_ACCELERATED | REND_VSYNC);
    if (!ren) ren = S.CreateRenderer(win, -1, 0);
    if (!ren) { fprintf(stderr, "launcher: renderer: %s\n", S.GetError()); S.Quit(); return 0; }
    S.SetRenderDrawBlendMode(ren, BLEND);
    S.ShowCursor(0);
    atlas = S.CreateTexture(ren, PIXEL_ARGB8888, 0, ATLAS_W, ATLAS_H);
    uint32_t *px = malloc((size_t)ATLAS_W * ATLAS_H * 4);
    for (size_t k = 0; k < (size_t)ATLAS_W * ATLAS_H; k++) px[k] = ((uint32_t)ATLAS[k] << 24) | 0xFFFFFFu;
    S.UpdateTexture(atlas, NULL, px, ATLAS_W * 4);
    free(px);
    S.SetTextureBlendMode(atlas, BLEND);

    for (int j = 0; j < S.NumJoysticks(); j++) {
        if (S.IsGameController(j)) { if (S.GameControllerOpen(j)) hay_controller = 1; }
        else S.JoystickOpen(j);
    }

    cambiar(BUSCANDO);
    motor_lanzar("comprobar");
    int salir = 0;
    while (!salir) {
        Evento e;
        while (S.PollEvent(&e)) {
            if (e.type == EV_QUIT) salir = 1;
            if (e.type == EV_CADDED) { int idx = (int)ev_u32(&e, 8); if (S.IsGameController(idx) && S.GameControllerOpen(idx)) hay_controller = 1; }
            if (e.type == EV_JOYADDED) { int idx = (int)ev_u32(&e, 8); if (!S.IsGameController(idx)) S.JoystickOpen(idx); }
            int b = boton_de_evento(&e);
            if (e.type == EV_JOYBUTTONDOWN && !hay_controller) {
                /* mando sin mapeo de SDL (con mapeo llegan los dos eventos: se usa el de GameController) */
                uint8_t jb = e.raw[12];
                b = jb == 0 ? ACEPTAR : jb == 1 ? VOLVER : NADA;
            }
            if (b == NADA) continue;
            switch (estado) {
            case BUSCANDO: if (b == VOLVER) salir = 1; break;
            case ALDIA: case SINRED: case FALLO: case LISTO: salir = 1; break;
            case NUEVA:
                if (b == ACEPTAR) { progreso = 0; copiar(texto_progreso, sizeof texto_progreso, "Preparando..."); cambiar(ACTUALIZANDO); motor_lanzar("actualizar"); }
                else salir = 1;
                break;
            case ACTUALIZANDO: break;   /* no se corta a mitad de camino */
            }
        }
        motor_leer();
        double t = ahora() - t_estado;
        if ((estado == ALDIA || estado == SINRED) && t > 3) salir = 1;
        if (estado == LISTO && t > 2.5) salir = 1;
        if (estado == FALLO && t > 15) salir = 1;
        if (estado == BUSCANDO && t > 40) { copiar(texto_error, sizeof texto_error, "no contestó a tiempo"); cambiar(SINRED); }
        dibujar();
        S.Delay(8);
    }
    if (motor_vivo() && estado == BUSCANDO) motor_cortar();   /* solo se corta la búsqueda, nunca una instalación */
    S.DestroyRenderer(ren);
    S.DestroyWindow(win);
    S.Quit();
    if (motor_vivo()) motor_esperar();
    return 0;
}

#ifdef _WIN32
static void abrir_juego(void) {
    wchar_t ruta[1200], game[1024] = L"", exe[1100];
    char u8[2048] = "";
    swprintf(ruta, 1200, L"%ls\\config\\juego", base);
    FILE *f = _wfopen(ruta, L"rb");
    if (f) { size_t n = fread(u8, 1, sizeof u8 - 1, f); u8[n] = 0; fclose(f); }
    u8[strcspn(u8, "\r\n")] = 0;
    MultiByteToWideChar(CP_UTF8, 0, u8, -1, game, 1024);
    swprintf(exe, 1100, L"%ls\\fifa13.exe", game);
    SHELLEXECUTEINFOW e = {.cbSize = sizeof e, .fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_FLAG_NO_UI, .lpFile = exe, .lpDirectory = game, .nShow = SW_SHOWNORMAL};
    if (!game[0] || !ShellExecuteExW(&e)) {
        fprintf(stderr, "launcher: no se pudo abrir el juego (%lu)\n", GetLastError());
        MessageBoxW(NULL, L"No se pudo abrir FIFA 13. Volvé a correr CONFIGURAR.bat para indicar dónde está el juego.", L"FIFA 13 Históricos", MB_ICONERROR);
        return;
    }
    if (e.hProcess) { WaitForSingleObject(e.hProcess, INFINITE); CloseHandle(e.hProcess); }
}
#endif

int main(int argc, char **argv) {
#ifdef _WIN32
    HANDLE unico = CreateMutexW(NULL, TRUE, L"fifa13-historicos-launcher");      /* doble clic repetido: uno solo */
    if (unico && GetLastError() == ERROR_ALREADY_EXISTS) return 0;
    GetModuleFileNameW(NULL, base, 1000);                                        /* base/bin/fifa13-launcher.exe -> base */
    for (int k = 0; k < 2; k++) { wchar_t *b = wcsrchr(base, L'\\'); if (b) *b = 0; }
    SetEnvironmentVariableW(L"FIFA13H_BASE", base);
    wchar_t reg[1100];
    swprintf(reg, 1100, L"%ls\\launcher.log", base);
    if (_wfreopen(reg, L"w", stderr)) setvbuf(stderr, NULL, _IONBF, 0);
    launcher(argc, argv);
    abrir_juego();
    return 0;
#else
    return launcher(argc, argv);
#endif
}
