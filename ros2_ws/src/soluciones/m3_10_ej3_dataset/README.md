# Solución del ejercicio 3 del módulo 3.10: publicar un dataset

Explicación completa en
[docs/fase3_avanzado/soluciones/3_10_rendimiento_reproducibilidad.md](../../../../docs/fase3_avanzado/soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-3).

- `make_dataset.sh`: recorta, filtra, comprime, añade metadatos y calcula las sumas SHA-256.
- `step1_tf_static.yaml`, `publish_output.yaml`: opciones de `ros2 bag convert`.
- `DATASET_CARD.md`: plantilla de la ficha del dataset (se copia como `README.md`).
- `COLCON_IGNORE`: colcon no trata esta carpeta como un paquete.
