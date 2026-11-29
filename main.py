import math
import random
import pygame

# =============================================================================
# CONSTANTS & CONFIGURATION
# =============================================================================

# Görüntü ayarları
WINDOW_MARGIN = 120

# Harita oluşturma ayarları
RANDOMIZE = True
RANDOM_SEED = None  # Tekrarlanabilir haritalar için bir sayı girin
SEGMENT_COLUMNS_RANGE = (1, 4)
SEGMENT_ROWS_RANGE = (1, 5)
STALLS_PER_ROW_RANGE = (5, 15)
DEFAULT_SEGMENT_COLUMNS = 2
DEFAULT_SEGMENT_ROWS = 3
DEFAULT_STALLS_PER_ROW = 7

# Birim ölçeklendirme
PIXELS_PER_UNIT = 2
LINE_WIDTH = PIXELS_PER_UNIT
HALF_LINE_WIDTH = LINE_WIDTH // 2
DASH_LENGTH = 16 * PIXELS_PER_UNIT
DASH_GAP = 12 * PIXELS_PER_UNIT

# Park yeri boyutları
STALL_WIDTH = 18 * PIXELS_PER_UNIT
STALL_DEPTH = 36 * PIXELS_PER_UNIT
PARKABLE_WIDTH = STALL_WIDTH - LINE_WIDTH
PARKABLE_DEPTH = STALL_DEPTH - HALF_LINE_WIDTH

# Araba boyutları
CAR_LENGTH = 32 * PIXELS_PER_UNIT
CAR_WIDTH = 12 * PIXELS_PER_UNIT

# Yol boyutları
SEGMENT_AISLE_WIDTH = 48 * PIXELS_PER_UNIT
SEGMENT_ROAD_WIDTH = 48 * PIXELS_PER_UNIT
ROAD_WIDTH = 48 * PIXELS_PER_UNIT

# Fizik sabitleri
MAX_SPEED = 150
MIN_SPEED = -70
ACCELERATION = 220
BRAKE_DECELERATION = 3300 / 7
FRICTION = 55
STEERING_RATE = 2.4
PARK_ANGLE_TOLERANCE = 0.2  # radyan
SPAWN_ATTEMPTS = 1000

# Açılar arabanın yönüne göredir; mesafeler world unit cinsindendir.
VISION_SECTORS = (
    (-70, 70, 204),      # Ön: 140 derece
    (-110, 110, 147),    # Ön ve iki yan: 220 derece
    (70, 290, 91),       # Arka ve iki yan: 220 derece
)
VISION_ARC_STEP_DEGREES = 1
SHOW_SENSOR_RAYS = True

# Renkler
COLOR_BACKGROUND = (35, 40, 45)
COLOR_ROAD = (55, 58, 60)
COLOR_LOT = (70, 75, 78)
COLOR_BORDER = (220, 45, 45)
COLOR_DASH = (230, 200, 90)
COLOR_SLOT_LINE = (230, 230, 230)
COLOR_PARKED_CAR = (190, 90, 75)
COLOR_PLAYER_CAR = (70, 155, 230)
COLOR_VISION_TRANSPARENT = (1, 0, 1)

# =============================================================================
# INITIALIZATION
# =============================================================================

pygame.init()

DESKTOP_WIDTH, DESKTOP_HEIGHT = pygame.display.get_desktop_sizes()[0]
WIDTH = max(1, DESKTOP_WIDTH - WINDOW_MARGIN)
HEIGHT = max(1, DESKTOP_HEIGHT - WINDOW_MARGIN)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Parking Simulator Prototype")
clock = pygame.time.Clock()
# human version
human_score = 0
human_score_font = pygame.font.Font(None, 36)


def update_human_score(event=None, surface=None):
    global human_score

    if event == "crash":
        human_score = 0
    elif event == "success":
        human_score += 1

    if surface is not None:
        score_image = human_score_font.render(
            str(human_score),
            True,
            (255, 255, 255),
        )
        surface.blit(score_image, (12, 12))
# human version

map_rng = random.Random(RANDOM_SEED)

# =============================================================================
# GEOMETRY UTILITIES
# =============================================================================


def get_car_corners(center, size, angle):
    # Döndürülmüş bir dikdörtgenin 4 köşe noktasını returnler.
    half_length, half_width = size[0] / 2, size[1] / 2
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    corners = []
    for lx, ly in (
        (-half_length, -half_width),
        (half_length, -half_width),
        (half_length, half_width),
        (-half_length, half_width),
    ):
        corners.append((
            center[0] + lx * cos_a - ly * sin_a,
            center[1] + lx * sin_a + ly * cos_a,
        ))
    return corners


def rect_to_polygon(rect):
    # Pygame Rect nesnesini köşe noktalarının listesine dönüştürür.
    return [
        (rect.left, rect.top),
        (rect.right, rect.top),
        (rect.right, rect.bottom),
        (rect.left, rect.bottom),
    ]


def polygons_overlap(poly_a, poly_b):
    # İki polygon arasında SAT (Ayırıcı Eksen Teoremi) çarpışma denetimi yapar.
    for polygon in (poly_a, poly_b):
        for i in range(len(polygon)):
            p1 = polygon[i]
            p2 = polygon[(i + 1) % len(polygon)]

            # Ayırıcı eksen olarak kenar normali
            axis = (-(p2[1] - p1[1]), p2[0] - p1[0])

            proj_a = [p[0] * axis[0] + p[1] * axis[1] for p in poly_a]
            proj_b = [p[0] * axis[0] + p[1] * axis[1] for p in poly_b]

            if max(proj_a) < min(proj_b) or max(proj_b) < min(proj_a):
                return False
    return True


def check_collision(polygon, obstacles):
    # Bir polygonun herhangi bir engelle çarpışıp çarpışmadığını denetler.
    return any(polygons_overlap(polygon, obs) for obs in obstacles)

def cast_ray_to_obstacles(origin, angle):
    # En yakın engel temas noktasını; engel yoksa dünya sınırını döndürür.
    direction_x = math.cos(angle)
    direction_y = math.sin(angle)

    boundary_distances = []
    if direction_x > 0:
        boundary_distances.append((WORLD_WIDTH - origin[0]) / direction_x)
    elif direction_x < 0:
        boundary_distances.append(-origin[0] / direction_x)

    if direction_y > 0:
        boundary_distances.append((WORLD_HEIGHT - origin[1]) / direction_y)
    elif direction_y < 0:
        boundary_distances.append(-origin[1] / direction_y)

    nearest_distance = min(boundary_distances)

    for polygon in obstacles:
        for index, start in enumerate(polygon):
            end = polygon[(index + 1) % len(polygon)]
            edge_x = end[0] - start[0]
            edge_y = end[1] - start[1]
            denominator = direction_x * edge_y - direction_y * edge_x

            if abs(denominator) < 1e-9:
                continue

            offset_x = start[0] - origin[0]
            offset_y = start[1] - origin[1]
            distance = (
                offset_x * edge_y - offset_y * edge_x
            ) / denominator
            edge_fraction = (
                offset_x * direction_y - offset_y * direction_x
            ) / denominator

            if (
                0 <= distance < nearest_distance
                and 0 <= edge_fraction <= 1
            ):
                nearest_distance = distance

    return (
        origin[0] + direction_x * nearest_distance,
        origin[1] + direction_y * nearest_distance,
    )

def car_fits_in_area(center, heading, area):
    # Arabanın kenarlara değmeden dikdörtgen bir alana sığıp sığmadığını denetler.
    corners = get_car_corners(center, (CAR_LENGTH, CAR_WIDTH), heading)
    clearance = LINE_WIDTH
    return all(
        area.left + clearance <= px <= area.right - clearance
        and area.top + clearance <= py <= area.bottom - clearance
        for px, py in corners
    )


# =============================================================================
# DRAWING UTILITIES
# =============================================================================


def draw_dashed_line(surface, start, end):
    # İki nokta arasına kesikli çizgi çizer.
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return

    dir_x, dir_y = dx / length, dy / length
    distance = 0.0

    while distance < length:
        dash_end = min(distance + DASH_LENGTH, length)
        p1 = (round(start[0] + dir_x * distance), round(start[1] + dir_y * distance))
        p2 = (round(start[0] + dir_x * dash_end), round(start[1] + dir_y * dash_end))
        pygame.draw.line(surface, COLOR_DASH, p1, p2, LINE_WIDTH)
        distance += DASH_LENGTH + DASH_GAP

def apply_vision_mask(surface, mask_surface, center, heading, scale):
    # Arabanın görüş konilerinin birleşimi dışında kalan ekran piksellerini gizler.
    mask_surface.fill(COLOR_BACKGROUND)

    for start_degrees, end_degrees, range_units in VISION_SECTORS:
        sample_count = math.ceil(
            (end_degrees - start_degrees) / VISION_ARC_STEP_DEGREES
        )
        radius = range_units * PIXELS_PER_UNIT * scale
        points = [(round(center[0]), round(center[1]))]

        for sample in range(sample_count + 1):
            relative_degrees = (
                start_degrees
                + (end_degrees - start_degrees) * sample / sample_count
            )
            angle = heading + math.radians(relative_degrees)
            points.append((
                round(center[0] + math.cos(angle) * radius),
                round(center[1] + math.sin(angle) * radius),
            ))

        pygame.draw.polygon(
            mask_surface,
            COLOR_VISION_TRANSPARENT,
            points,
        )

    surface.blit(mask_surface, (0, 0))

def draw_sensor_rays(surface, scale, offset_x, offset_y):
    # Oyuncu arabasından en yakın engellere kadar yalnızca ekranda görünen sekiz ışın çizer.
    world_origin = (x, y)
    screen_origin = (
        round(offset_x + x * scale),
        round(offset_y + y * scale),
    )
    ray_width = max(1, round(LINE_WIDTH * scale))

    corner_angle = math.atan2(CAR_WIDTH / 2, CAR_LENGTH / 2)

    ray_angle_offsets = (
        0.0,
        corner_angle,
        math.pi / 2,
        math.pi - corner_angle,
        math.pi,
        math.pi + corner_angle,
        3 * math.pi / 2,
        math.tau - corner_angle,
    )

    for relative_angle in ray_angle_offsets:
        angle = heading + relative_angle
        world_end = cast_ray_to_obstacles(world_origin, angle)
        screen_end = (
            round(offset_x + world_end[0] * scale),
            round(offset_y + world_end[1] * scale),
        )

        pygame.draw.line(
            surface,
            COLOR_PLAYER_CAR,
            screen_origin,
            screen_end,
            ray_width,
        )

# =============================================================================
# MAP GENERATION
# =============================================================================


def determine_map_dimensions():
    # Rastgeleleştirme ayarlarına göre segment ve park yeri sayılarını belirler.
    global SEGMENT_COLUMNS, SEGMENT_ROWS, STALLS_PER_ROW

    if RANDOMIZE:
        SEGMENT_COLUMNS = map_rng.randint(*SEGMENT_COLUMNS_RANGE)
        SEGMENT_ROWS = map_rng.randint(*SEGMENT_ROWS_RANGE)
        STALLS_PER_ROW = map_rng.randint(*STALLS_PER_ROW_RANGE)
    else:
        SEGMENT_COLUMNS = DEFAULT_SEGMENT_COLUMNS
        SEGMENT_ROWS = DEFAULT_SEGMENT_ROWS
        STALLS_PER_ROW = DEFAULT_STALLS_PER_ROW


def calculate_layout():
    # Tüm yerleşim boyutlarını hesaplar ve dünya yüzeyini oluşturur.
    global SEGMENT_WIDTH, SEGMENT_HEIGHT, LOT_WIDTH, LOT_HEIGHT
    global TOTAL_SPACES, WORLD_WIDTH, WORLD_HEIGHT
    global world_surface, static_world_surface, vision_surface

    SEGMENT_WIDTH = STALL_WIDTH * STALLS_PER_ROW
    SEGMENT_HEIGHT = 2 * STALL_DEPTH + SEGMENT_AISLE_WIDTH

    LOT_WIDTH = SEGMENT_COLUMNS * SEGMENT_WIDTH + (SEGMENT_COLUMNS - 1) * SEGMENT_ROAD_WIDTH
    LOT_HEIGHT = SEGMENT_ROWS * SEGMENT_HEIGHT
    TOTAL_SPACES = SEGMENT_COLUMNS * SEGMENT_ROWS * 2 * STALLS_PER_ROW

    WORLD_WIDTH = LOT_WIDTH + (ROAD_WIDTH + LINE_WIDTH) * 2
    WORLD_HEIGHT = LOT_HEIGHT + (ROAD_WIDTH + LINE_WIDTH) * 2
    world_surface = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT))
    static_world_surface = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT))
    vision_surface = pygame.Surface((WIDTH, HEIGHT))
    vision_surface.set_colorkey(COLOR_VISION_TRANSPARENT)


def create_boundary_rects():
    # Otopark, yollar ve sınırlar için dikdörtgenleri oluşturur.
    global LOT, ROAD, ROAD_CENTERLINE, OUTER_BORDER, BOUNDARY_MARGIN

    BOUNDARY_MARGIN = LINE_WIDTH
    LOT = pygame.Rect(
        ROAD_WIDTH + BOUNDARY_MARGIN,
        ROAD_WIDTH + BOUNDARY_MARGIN,
        LOT_WIDTH,
        LOT_HEIGHT,
    )
    ROAD = LOT.inflate(ROAD_WIDTH * 2, ROAD_WIDTH * 2)
    ROAD_CENTERLINE = LOT.inflate(ROAD_WIDTH, ROAD_WIDTH)
    OUTER_BORDER = ROAD.inflate(LINE_WIDTH * 2, LINE_WIDTH * 2)


def create_drivable_areas():
    # Arabanın sürebilceği bütün alanları temsil eden dikdörtgenleri oluşturur.
    global DRIVABLE_AREAS, SPAWN_CLEARANCE

    SPAWN_CLEARANCE = LINE_WIDTH
    DRIVABLE_AREAS = [
        # Üst yol
        pygame.Rect(ROAD.left, ROAD.top, ROAD.width, LOT.top - ROAD.top),
        # Alt yol
        pygame.Rect(ROAD.left, LOT.bottom, ROAD.width, ROAD.bottom - LOT.bottom),
        # Sol yol
        pygame.Rect(ROAD.left, LOT.top, LOT.left - ROAD.left, LOT.height),
        # Sağ yol
        pygame.Rect(LOT.right, LOT.top, ROAD.right - LOT.right, LOT.height),
    ]

    # Segmentler arasındaki dikey yollar
    for col in range(1, SEGMENT_COLUMNS):
        road_x = LOT.left + col * SEGMENT_WIDTH + (col - 1) * SEGMENT_ROAD_WIDTH
        DRIVABLE_AREAS.append(pygame.Rect(road_x, LOT.top, SEGMENT_ROAD_WIDTH, LOT.height))

    # Her segmentin içindeki geçiş yolları
    for seg_x, seg_y in SEGMENT_ORIGINS:
        DRIVABLE_AREAS.append(pygame.Rect(
            seg_x, seg_y + STALL_DEPTH, SEGMENT_WIDTH, SEGMENT_AISLE_WIDTH
        ))


def create_segment_origins():
    # Her segmentin sol üst köşesini hesaplar.
    global SEGMENT_ORIGINS
    SEGMENT_ORIGINS = [
        (
            LOT.left + col * (SEGMENT_WIDTH + SEGMENT_ROAD_WIDTH),
            LOT.top + row * SEGMENT_HEIGHT,
        )
        for row in range(SEGMENT_ROWS)
        for col in range(SEGMENT_COLUMNS)
    ]


def create_parking_slots():
    # Tüm park yeri dikdörtgenlerini oluşturur.
    global slots

    slots = []
    for seg_x, seg_y in SEGMENT_ORIGINS:
        top_has_separator = seg_y > LOT.top
        bottom_has_separator = seg_y + SEGMENT_HEIGHT < LOT.bottom

        slot_rows = (
            (seg_y + (HALF_LINE_WIDTH if top_has_separator else 0),
             PARKABLE_DEPTH if top_has_separator else STALL_DEPTH),
            (seg_y + STALL_DEPTH + SEGMENT_AISLE_WIDTH,
             PARKABLE_DEPTH if bottom_has_separator else STALL_DEPTH),
        )

        for row_idx, (slot_y, slot_depth) in enumerate(slot_rows):
            for col_idx in range(STALLS_PER_ROW):
                slot_x = seg_x + col_idx * STALL_WIDTH + HALF_LINE_WIDTH
                slots.append((pygame.Rect(slot_x, slot_y, PARKABLE_WIDTH, slot_depth), row_idx))


def populate_parked_cars():
    # Dolu park yerlerini rastgele belirler ve park etmiş araba verilerini oluşturur.
    global OCCUPIED, OCCUPIED_CAR_COUNT, parked_cars

    if RANDOMIZE:
        min_cars = (TOTAL_SPACES + 4) // 5
        max_cars = (4 * TOTAL_SPACES) // 5
        OCCUPIED_CAR_COUNT = map_rng.randint(min_cars, max_cars)
    else:
        OCCUPIED_CAR_COUNT = round(4 * TOTAL_SPACES / 7)

    if not 0 <= OCCUPIED_CAR_COUNT < TOTAL_SPACES:
        raise ValueError("Occupied car count must leave at least one empty space.")

    OCCUPIED = set(map_rng.sample(range(len(slots)), OCCUPIED_CAR_COUNT))

    parked_cars = []
    for idx in OCCUPIED:
        slot, row = slots[idx]
        angle = -math.pi / 2 if row == 0 else math.pi / 2
        parked_cars.append((slot.center, (CAR_LENGTH, CAR_WIDTH), angle))


def create_obstacles():
    # Sınırlar ve park etmiş arabalardan polygon engeller oluşturur.
    global obstacles

    border_rects = (
        pygame.Rect(OUTER_BORDER.left, OUTER_BORDER.top, OUTER_BORDER.width, LINE_WIDTH),
        pygame.Rect(OUTER_BORDER.left, OUTER_BORDER.bottom - LINE_WIDTH, OUTER_BORDER.width, LINE_WIDTH),
        pygame.Rect(OUTER_BORDER.left, OUTER_BORDER.top + LINE_WIDTH, LINE_WIDTH, OUTER_BORDER.height - 2 * LINE_WIDTH),
        pygame.Rect(OUTER_BORDER.right - LINE_WIDTH, OUTER_BORDER.top + LINE_WIDTH, LINE_WIDTH, OUTER_BORDER.height - 2 * LINE_WIDTH),
    )

    obstacles = [rect_to_polygon(r) for r in border_rects]
    obstacles.extend(get_car_corners(c, s, a) for c, s, a in parked_cars)


def generate_episode():
    # Rastgele yerleşim ve araba konumlarıyla yeni bir otopark bölümü oluşturur.
    determine_map_dimensions()
    calculate_layout()

    if min(SEGMENT_COLUMNS, SEGMENT_ROWS, STALLS_PER_ROW) < 1:
        raise ValueError("Map dimensions must all be positive.")

    create_boundary_rects()
    create_segment_origins()
    create_drivable_areas()
    create_parking_slots()
    populate_parked_cars()
    create_obstacles()
    render_static_world()


# =============================================================================
# SPAWN & RESET
# =============================================================================


def find_spawn_pose():
    # Yol üzerinde geçerli, rastgele bir başlangıç konumu bulur.
    for _ in range(SPAWN_ATTEMPTS):
        area = map_rng.choice(DRIVABLE_AREAS)
        center = (
            map_rng.uniform(area.left + SPAWN_CLEARANCE, area.right - SPAWN_CLEARANCE),
            map_rng.uniform(area.top + SPAWN_CLEARANCE, area.bottom - SPAWN_CLEARANCE),
        )
        heading = map_rng.uniform(0, math.tau)

        if car_fits_in_area(center, heading, area):
            return center[0], center[1], heading

    raise RuntimeError("Could not find a safe random starting pose.")


def reset():
    # Oyuncu arabasını geçerli bir başlangıç konumuna sıfırlar.
    if RANDOMIZE:
        sx, sy, sh = find_spawn_pose()
        return sx, sy, sh, 0.0

    # Rastgele olmayan mod için sabit başlangıç konumu
    return (
        (ROAD.left + LOT.left) / 2,
        (ROAD.top + ROAD.bottom) / 2,
        0.0,
        0.0,
    )


# =============================================================================
# PHYSICS & GAME LOGIC
# =============================================================================


def update_physics(keys, dt):
    # Girdiye göre araba fiziğini günceller ve yeni durumu returnler.
    global x, y, heading, speed

    throttle = int(keys[pygame.K_UP]) - int(keys[pygame.K_DOWN])
    steering = int(keys[pygame.K_RIGHT]) - int(keys[pygame.K_LEFT])

    # İvmelenme / frenleme
    if throttle < 0 and speed > 0:
        speed = max(0, speed - BRAKE_DECELERATION * dt)
    else:
        speed += throttle * ACCELERATION * dt

    # Girdi olmadığında sürtünme
    if throttle == 0:
        if speed > 0:
            speed = max(0, speed - FRICTION * dt)
        elif speed < 0:
            speed = min(0, speed + FRICTION * dt)

    speed = max(MIN_SPEED, min(MAX_SPEED, speed))

    # Fren yapılırken direksiyonu devre dışı bırak
    if throttle != 0 and speed * throttle <= 0:
        steering = 0

    # Konumu güncelle
    old_x, old_y, old_heading = x, y, heading
    heading += steering * STEERING_RATE * (speed / MAX_SPEED) * dt
    x += math.cos(heading) * speed * dt
    y += math.sin(heading) * speed * dt

    return old_x, old_y, old_heading


def check_collision_with_obstacles():
    # Oyuncu arabası herhangi bir engelle çarpışırsa True returnler.
    car_poly = get_car_corners((x, y), (CAR_LENGTH, CAR_WIDTH), heading)
    return check_collision(car_poly, obstacles)


def check_parking_success():
    # Araba boş bir park yerine doğru şekilde park edildiyse True döndürür.
    car_poly = get_car_corners((x, y), (CAR_LENGTH, CAR_WIDTH), heading)

    for idx, (slot, row) in enumerate(slots):
        if idx in OCCUPIED:
            continue

        # Tüm köşelerin park yeri içinde olup olmadığını denetle
        if not all(slot.collidepoint(pt) for pt in car_poly):
            continue

        # Açı hizalamasını denetle
        expected = -math.pi / 2 if row == 0 else math.pi / 2
        angle_err = abs((heading - expected + math.pi) % (2 * math.pi) - math.pi)
        reverse_err = abs((heading - expected - math.pi + math.pi) % (2 * math.pi) - math.pi)

        if min(angle_err, reverse_err) < PARK_ANGLE_TOLERANCE:
            return True

    return False


# =============================================================================
# RENDERING
# =============================================================================


def render_static_world():
    # Dünyanın tamamını static_world_surface üzerine çizer.
    static_world_surface.fill(COLOR_BACKGROUND)

    # Dış yol ve sınır
    pygame.draw.rect(static_world_surface, COLOR_ROAD, ROAD)
    pygame.draw.rect(static_world_surface, COLOR_BORDER, OUTER_BORDER, LINE_WIDTH)

    # Dış yolun orta çizgisindeki kesikli işaretler
    rc = ROAD_CENTERLINE
    draw_dashed_line(static_world_surface, rc.topleft, (rc.right - 1, rc.top))
    draw_dashed_line(static_world_surface, (rc.right - 1, rc.top), (rc.right - 1, rc.bottom - 1))
    draw_dashed_line(static_world_surface, (rc.right - 1, rc.bottom - 1), (rc.left, rc.bottom - 1))
    draw_dashed_line(static_world_surface, (rc.left, rc.bottom - 1), rc.topleft)

    # Otopark arka planı
    pygame.draw.rect(static_world_surface, COLOR_LOT, LOT)

    # Segmentler arasındaki iç yollar
    for col in range(1, SEGMENT_COLUMNS):
        road_x = LOT.left + col * SEGMENT_WIDTH + (col - 1) * SEGMENT_ROAD_WIDTH
        vroad = pygame.Rect(road_x, LOT.top, SEGMENT_ROAD_WIDTH, LOT.height)
        pygame.draw.rect(static_world_surface, COLOR_ROAD, vroad)
        draw_dashed_line(static_world_surface, (vroad.centerx, vroad.top), (vroad.centerx, vroad.bottom))

    # Park yerlerini ayıran çizgiler
    for seg_col in range(SEGMENT_COLUMNS):
        seg_x = LOT.left + seg_col * (SEGMENT_WIDTH + SEGMENT_ROAD_WIDTH)

        for div in range(STALLS_PER_ROW + 1):
            line_x = seg_x + div * SEGMENT_WIDTH // STALLS_PER_ROW

            for seg_row in range(SEGMENT_ROWS):
                seg_y = LOT.top + seg_row * SEGMENT_HEIGHT
                top_y = seg_y
                bot_y = seg_y + STALL_DEPTH + SEGMENT_AISLE_WIDTH

                pygame.draw.line(static_world_surface, COLOR_SLOT_LINE,
                                 (line_x - HALF_LINE_WIDTH, top_y),
                                 (line_x - HALF_LINE_WIDTH, top_y + STALL_DEPTH), LINE_WIDTH)
                pygame.draw.line(static_world_surface, COLOR_SLOT_LINE,
                                 (line_x - HALF_LINE_WIDTH, bot_y),
                                 (line_x - HALF_LINE_WIDTH, bot_y + STALL_DEPTH), LINE_WIDTH)

    # Segment satırları arasındaki yatay ayırıcılar
    for seg_row in range(1, SEGMENT_ROWS):
        boundary_y = LOT.top + seg_row * SEGMENT_HEIGHT
        for seg_col in range(SEGMENT_COLUMNS):
            seg_x = LOT.left + seg_col * (SEGMENT_WIDTH + SEGMENT_ROAD_WIDTH)
            pygame.draw.line(static_world_surface, COLOR_SLOT_LINE,
                             (seg_x, boundary_y - HALF_LINE_WIDTH),
                             (seg_x + SEGMENT_WIDTH, boundary_y - HALF_LINE_WIDTH), LINE_WIDTH)

    # Park etmiş arabalar
    for center, size, angle in parked_cars:
        pygame.draw.polygon(static_world_surface, COLOR_PARKED_CAR, get_car_corners(center, size, angle))

def render_world():
    # Önbelleğe alınmış sabit sahneyi mevcut oyuncu arabasıyla birleştirir.
    world_surface.blit(static_world_surface, (0, 0))

    pygame.draw.polygon(
        world_surface,
        COLOR_PLAYER_CAR,
        get_car_corners((x, y), (CAR_LENGTH, CAR_WIDTH), heading),
    )


def render_to_screen():
    # Dünyayı ölçekler, ardından görüş konilerinin dışındaki her şeyi maskeler.
    scale = min(WIDTH / WORLD_WIDTH, HEIGHT / WORLD_HEIGHT)
    render_w = round(WORLD_WIDTH * scale)
    render_h = round(WORLD_HEIGHT * scale)

    scaled = pygame.transform.smoothscale(world_surface, (render_w, render_h))
    offset_x = (WIDTH - render_w) // 2
    offset_y = (HEIGHT - render_h) // 2

    screen.fill(COLOR_BACKGROUND)
    screen.blit(scaled, (offset_x, offset_y))

    screen_center = (
        offset_x + x * scale,
        offset_y + y * scale,
    )
    apply_vision_mask(
        screen,
        vision_surface,
        screen_center,
        heading,
        scale,
    )
    if SHOW_SENSOR_RAYS:
        draw_sensor_rays(screen, scale, offset_x, offset_y)
    update_human_score(surface=screen) #human version
    pygame.display.flip()


# =============================================================================
# MAIN LOOP
# =============================================================================


def main():
    global x, y, heading, speed, crashed, parked, running

    generate_episode()
    x, y, heading, speed = reset()
    crashed = False
    parked = False
    running = True

    while running:
        dt = min(clock.tick(60) / 1000, 0.05)

        # Event handling
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                if crashed or parked:
                    generate_episode()
                    x, y, heading, speed = reset()
                    crashed = False
                    parked = False

        # Game logic
        if not crashed and not parked:
            keys = pygame.key.get_pressed()
            old_x, old_y, old_heading = update_physics(keys, dt)

            if check_collision_with_obstacles():
                x, y, heading = old_x, old_y, old_heading
                speed = 0
                update_human_score("crash") # human version
                crashed = True
            elif check_parking_success():
                update_human_score("success") # human version
                parked = True
                speed = 0

        # Rendering
        render_world()
        render_to_screen()

    pygame.quit()


if __name__ == "__main__":
    main()
