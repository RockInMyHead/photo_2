#!/usr/bin/env python3
"""
Скрипт для установки дополнительных зависимостей для улучшенного распознавания лиц
"""

import subprocess
import sys
import os

def install_package(package):
    """Установка пакета с выводом результата"""
    print(f"📦 Устанавливаю {package}...")
    try:
        result = subprocess.run([
            sys.executable, "-m", "pip", "install", package
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"✅ {package} установлен успешно")
            return True
        else:
            print(f"❌ Ошибка установки {package}: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False

def main():
    """Главная функция установки"""
    print("🚀 Установка зависимостей для улучшенного распознавания лиц")
    print("=" * 60)
    
    # Основные зависимости
    packages = [
        "scikit-learn>=1.3.0",
        "scipy>=1.11.0",
        "insightface>=0.7.3",
        "onnxruntime>=1.16.0"
    ]
    
    # Опциональные зависимости для еще лучшего качества
    optional_packages = [
        "dlib",  # Для дополнительного распознавания
        "hdbscan",  # Для улучшенной кластеризации
        "tqdm"  # Для прогресс-баров
    ]
    
    print("📋 Устанавливаю основные зависимости...")
    success_count = 0
    
    for package in packages:
        if install_package(package):
            success_count += 1
    
    print(f"\n✅ Установлено {success_count}/{len(packages)} основных пакетов")
    
    print("\n📋 Устанавливаю опциональные зависимости...")
    optional_success = 0
    
    for package in optional_packages:
        if install_package(package):
            optional_success += 1
    
    print(f"\n✅ Установлено {optional_success}/{len(optional_packages)} опциональных пакетов")
    
    print("\n" + "=" * 60)
    print("🎉 Установка завершена!")
    print("\n📝 Что было улучшено:")
    print("• InsightFace - высокоточное распознавание лиц")
    print("• scikit-learn - улучшенная кластеризация")
    print("• dlib - дополнительное распознавание (если установлен)")
    print("• hdbscan - продвинутая кластеризация (если установлен)")
    print("\n🚀 Теперь запустите приложение для тестирования улучшенного алгоритма!")
    
    input("\nНажмите Enter для выхода...")

if __name__ == "__main__":
    main()
