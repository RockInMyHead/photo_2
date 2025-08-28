"""
Улучшенный процессор распознавания лиц с высокой точностью
Использует комбинацию методов для лучшего результата
"""

import os
import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal
from collections import defaultdict
from sklearn.cluster import DBSCAN
from sklearn.metrics.pairwise import cosine_similarity
import pickle
from .unicode_utils import imread_unicode

# Попытка импорта InsightFace для лучшего распознавания
try:
    import insightface
    from insightface.app import FaceAnalysis
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    INSIGHTFACE_AVAILABLE = False
    print("InsightFace не установлен. Используется базовое распознавание.")

# Попытка импорта dlib для дополнительного распознавания
try:
    import dlib
    DLIB_AVAILABLE = True
except ImportError:
    DLIB_AVAILABLE = False
    print("dlib не установлен. Используется OpenCV.")


class ImprovedFaceProcessor(QThread):
    """Улучшенный процессор распознавания лиц"""

    progress_updated = pyqtSignal(int, str)  # value, text
    processing_finished = pyqtSignal(dict)  # face_groups

    def __init__(self):
        super().__init__()
        self.photos = []
        self.photo_faces = {}  # photo_path -> list of face regions
        self.face_groups = {}  # group_id -> list of photos
        self.group_names = {}  # group_id -> name
        self.face_embeddings = {}  # face_id -> embedding
        self.face_photos = {}  # face_id -> photo_path
        
        # Инициализация моделей
        self.setup_models()
        
    def setup_models(self):
        """Настройка моделей распознавания"""
        # OpenCV каскады для детекции
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_eye.xml'
        )
        
        # InsightFace для высокоточного распознавания
        if INSIGHTFACE_AVAILABLE:
            try:
                self.insight_app = FaceAnalysis(
                    name='buffalo_l',
                    providers=['CPUExecutionProvider']
                )
                self.insight_app.prepare(ctx_id=0, det_size=(640, 640))
                print("✅ InsightFace загружен успешно")
            except Exception as e:
                print(f"⚠️ Ошибка загрузки InsightFace: {e}")
                self.insight_app = None
        else:
            self.insight_app = None
            
        # dlib для дополнительного распознавания
        if DLIB_AVAILABLE:
            try:
                self.dlib_detector = dlib.get_frontal_face_detector()
                self.dlib_predictor = dlib.shape_predictor(
                    "shape_predictor_68_face_landmarks.dat"
                )
                print("✅ dlib загружен успешно")
            except Exception as e:
                print(f"⚠️ dlib недоступен: {e}")
                self.dlib_detector = None
                self.dlib_predictor = None
        else:
            self.dlib_detector = None
            self.dlib_predictor = None

    def process_photos(self, photos):
        """Начать обработку фотографий"""
        self.photos = photos
        self.start()

    def run(self):
        """Обработка фотографий для распознавания лиц"""
        if not self.photos:
            self.processing_finished.emit({})
            return

        self.photo_faces = {}
        self.face_embeddings = {}
        self.face_photos = {}
        all_faces = []
        face_id = 0

        total_photos = len(self.photos)
        processed_photos = 0

        # Обработка каждой фотографии
        for photo_path in self.photos:
            if self.isInterruptionRequested():
                return

            try:
                # Проверка файла
                if not os.path.exists(photo_path):
                    continue

                file_size = os.path.getsize(photo_path)
                if file_size > 100 * 1024 * 1024:  # 100MB лимит
                    continue

                # Загрузка изображения
                image = imread_unicode(photo_path)
                if image is None:
                    continue

                # Предобработка изображения
                image = self.preprocess_image(image)
                
                # Детекция лиц разными методами
                faces = self.detect_faces_multi_method(image)
                
                if faces:
                    self.photo_faces[photo_path] = faces
                    
                    # Извлечение признаков для каждого лица
                    for face in faces:
                        embedding = self.extract_face_embedding(image, face)
                        if embedding is not None:
                            self.face_embeddings[face_id] = embedding
                            self.face_photos[face_id] = photo_path
                            
                            all_faces.append({
                                'id': face_id,
                                'photo': photo_path,
                                'face': face,
                                'embedding': embedding,
                                'area': face[2] * face[3]
                            })
                            face_id += 1

            except Exception as e:
                print(f"Ошибка обработки {photo_path}: {e}")
                continue

            processed_photos += 1
            progress = int((processed_photos / total_photos) * 100)
            self.progress_updated.emit(progress, f"Распознавание лиц: {processed_photos}/{total_photos}")

        # Группировка лиц по сходству
        if all_faces:
            self.face_groups = self.cluster_faces(all_faces)

        self.processing_finished.emit(self.face_groups)

    def preprocess_image(self, image):
        """Предобработка изображения для улучшения качества"""
        # Изменение размера больших изображений
        height, width = image.shape[:2]
        max_size = 2048  # Увеличенный размер для лучшего качества
        
        if max(height, width) > max_size:
            scale = max_size / max(height, width)
            new_width = int(width * scale)
            new_height = int(height * scale)
            image = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)

        # Улучшение контраста
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        
        # CLAHE для улучшения контраста
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        l = clahe.apply(l)
        
        # Сборка обратно
        lab = cv2.merge([l, a, b])
        image = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        
        return image

    def detect_faces_multi_method(self, image):
        """Детекция лиц несколькими методами"""
        faces = []
        
        # 1. OpenCV каскады
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        opencv_faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.05,  # Более точный масштаб
            minNeighbors=5,    # Больше соседей для точности
            minSize=(30, 30),  # Минимальный размер лица
            maxSize=(500, 500) # Максимальный размер лица
        )
        
        for (x, y, w, h) in opencv_faces:
            # Проверка наличия глаз для валидации
            roi_gray = gray[y:y+h, x:x+w]
            eyes = self.eye_cascade.detectMultiScale(roi_gray)
            if len(eyes) >= 1:  # Хотя бы один глаз
                faces.append((x, y, w, h))
        
        # 2. InsightFace детекция (если доступен)
        if self.insight_app:
            try:
                insight_faces = self.insight_app.get(image)
                for face in insight_faces:
                    bbox = face.bbox.astype(int)
                    x, y, w, h = bbox[0], bbox[1], bbox[2] - bbox[0], bbox[3] - bbox[1]
                    faces.append((x, y, w, h))
            except Exception as e:
                print(f"Ошибка InsightFace детекции: {e}")
        
        # 3. dlib детекция (если доступен)
        if self.dlib_detector:
            try:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                dlib_faces = self.dlib_detector(gray)
                for face in dlib_faces:
                    x, y, w, h = face.left(), face.top(), face.width(), face.height()
                    faces.append((x, y, w, h))
            except Exception as e:
                print(f"Ошибка dlib детекции: {e}")
        
        # Удаление дубликатов (пересекающиеся области)
        return self.remove_duplicate_faces(faces)

    def remove_duplicate_faces(self, faces):
        """Удаление дублирующихся лиц"""
        if len(faces) <= 1:
            return faces
            
        filtered_faces = []
        for i, face1 in enumerate(faces):
            is_duplicate = False
            x1, y1, w1, h1 = face1
            
            for j, face2 in enumerate(faces):
                if i == j:
                    continue
                    
                x2, y2, w2, h2 = face2
                
                # Вычисление пересечения
                x_overlap = max(0, min(x1 + w1, x2 + w2) - max(x1, x2))
                y_overlap = max(0, min(y1 + h1, y2 + h2) - max(y1, y2))
                overlap_area = x_overlap * y_overlap
                
                area1 = w1 * h1
                area2 = w2 * h2
                min_area = min(area1, area2)
                
                # Если пересечение больше 50% меньшей области - это дубликат
                if overlap_area > 0.5 * min_area:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                filtered_faces.append(face1)
        
        return filtered_faces

    def extract_face_embedding(self, image, face):
        """Извлечение признаков лица"""
        x, y, w, h = face
        
        # Вырезаем лицо с отступами
        margin = int(min(w, h) * 0.1)
        x1 = max(0, x - margin)
        y1 = max(0, y - margin)
        x2 = min(image.shape[1], x + w + margin)
        y2 = min(image.shape[0], y + h + margin)
        
        face_roi = image[y1:y2, x1:x2]
        
        if face_roi.size == 0:
            return None
            
        # InsightFace эмбеддинги (лучшее качество)
        if self.insight_app:
            try:
                insight_faces = self.insight_app.get(face_roi)
                if insight_faces:
                    return insight_faces[0].embedding
            except Exception as e:
                print(f"Ошибка InsightFace эмбеддинга: {e}")
        
        # Простые признаки OpenCV как fallback
        try:
            # Изменение размера для единообразия
            face_roi = cv2.resize(face_roi, (128, 128))
            
            # Преобразование в оттенки серого
            gray = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)
            
            # Извлечение HOG признаков
            hog = cv2.HOGDescriptor()
            features = hog.compute(gray)
            
            # Нормализация
            features = features.flatten()
            features = features / (np.linalg.norm(features) + 1e-8)
            
            return features
        except Exception as e:
            print(f"Ошибка извлечения признаков: {e}")
            return None

    def cluster_faces(self, faces):
        """Кластеризация лиц по сходству"""
        if not faces:
            return {}
            
        # Подготовка данных для кластеризации
        embeddings = []
        face_ids = []
        
        for face in faces:
            if face['embedding'] is not None:
                embeddings.append(face['embedding'])
                face_ids.append(face['id'])
        
        if not embeddings:
            return {}
            
        embeddings = np.array(embeddings)
        
        # Адаптивные параметры кластеризации
        n_samples = len(embeddings)
        
        if n_samples < 2:
            # Если только одно лицо
            return {0: [faces[0]['photo']]}
        
        # Вычисление матрицы сходства
        similarity_matrix = cosine_similarity(embeddings)
        
        # Адаптивный eps для DBSCAN
        if n_samples < 10:
            eps = 0.3  # Более строгое для малого количества
        elif n_samples < 50:
            eps = 0.25
        else:
            eps = 0.2  # Более строгое для большого количества
        
        # Кластеризация DBSCAN
        clustering = DBSCAN(
            eps=eps,
            min_samples=1,  # Минимум 1 образец в кластере
            metric='precomputed'
        )
        
        # Преобразование сходства в расстояние
        distance_matrix = 1 - similarity_matrix
        labels = clustering.fit_predict(distance_matrix)
        
        # Группировка результатов
        groups = defaultdict(list)
        for i, label in enumerate(labels):
            if label >= 0:  # Исключаем шум (-1)
                face_id = face_ids[i]
                photo_path = self.face_photos[face_id]
                if photo_path not in groups[label]:
                    groups[label].append(photo_path)
        
        return dict(groups)

    def get_face_count_for_photo(self, photo_path):
        """Получить количество лиц на фотографии"""
        return len(self.photo_faces.get(photo_path, []))

    def assign_name_to_group(self, group_id, name):
        """Назначить имя группе лиц"""
        self.group_names[group_id] = name

    def get_group_name(self, group_id):
        """Получить имя группы"""
        return self.group_names.get(group_id, f"Человек {group_id + 1}")

    def save_embeddings(self, filepath):
        """Сохранить эмбеддинги для повторного использования"""
        data = {
            'embeddings': self.face_embeddings,
            'photos': self.face_photos,
            'groups': self.face_groups,
            'names': self.group_names
        }
        with open(filepath, 'wb') as f:
            pickle.dump(data, f)

    def load_embeddings(self, filepath):
        """Загрузить сохраненные эмбеддинги"""
        if os.path.exists(filepath):
            with open(filepath, 'rb') as f:
                data = pickle.load(f)
                self.face_embeddings = data.get('embeddings', {})
                self.face_photos = data.get('photos', {})
                self.face_groups = data.get('groups', {})
                self.group_names = data.get('names', {})
