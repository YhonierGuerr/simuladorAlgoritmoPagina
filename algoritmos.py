algoritmos.py
def fifo(paginas, marcos):
    memoria = []
    fallos = 0
    secuencia = []

    for p in paginas:
        if p not in memoria:
            fallos += 1
            if len(memoria) < marcos:
                memoria.append(p)
            else:
                memoria.pop(0)
                memoria.append(p)
        secuencia.append(memoria.copy())

    return fallos, secuencia


def lru(paginas, marcos):
    memoria = []
    fallos = 0
    historial = []
    secuencia = []

    for p in paginas:
        if p not in memoria:
            fallos += 1
            if len(memoria) < marcos:
                memoria.append(p)
            else:
                lru_index = historial.index(min(historial))
                memoria[lru_index] = p
        historial.append(p)
        secuencia.append(memoria.copy())

    return fallos, secuencia


def opt(paginas, marcos):
    memoria = []
    fallos = 0
    secuencia = []

    for i, p in enumerate(paginas):
        if p not in memoria:
            fallos += 1
            if len(memoria) < marcos:
                memoria.append(p)
            else:
                futuro = paginas[i + 1:]
                indices = [futuro.index(x) if x in futuro else float("inf") for x in memoria]
                reemplazar = indices.index(max(indices))
                memoria[reemplazar] = p
        secuencia.append(memoria.copy())

    return fallos, secuencia


def clock(paginas, marcos):
    memoria = []
    punteros = []
    fallos = 0
    puntero = 0
    secuencia = []

    for p in paginas:
        if p in memoria:
            punteros[memoria.index(p)] = 1
        else:
            fallos += 1
            if len(memoria) < marcos:
                memoria.append(p)
                punteros.append(1)
            else:
                while punteros[puntero] == 1:
                    punteros[puntero] = 0
                    puntero = (puntero + 1) % marcos
                memoria[puntero] = p
                punteros[puntero] = 1
                puntero = (puntero + 1) % marcos
        secuencia.append(memoria.copy())

    return fallos, secuencia