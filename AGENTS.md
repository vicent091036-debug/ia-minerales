# Instrucciones para Codex · ia-minerales

Entrenamiento diario del modelo de minerales en GitHub Actions (ver README.md). Todo en español.

## Seguridad (obligatorio en cada fase)

- Nunca escribas claves, tokens ni contraseñas en el código. Léelas de variables de entorno y deja solo un `.env.example` con nombres, sin valores.
- No subas `.env`, `*.keystore`, `*.jks`, `*.pem`, `key.properties` ni `local.properties`. El check **Seguridad / Claves (Gitleaks)** del PR falla si aparecen.
- No añadas dependencias nuevas sin decirlo en el PR (nombre, versión y para qué). Nada de paquetes con scripts `postinstall` raros ni copiados de fuentes dudosas.
- Nada de `eval`, `shell: true` con texto que venga de fuera, ni `innerHTML` con datos de usuario.
- Si tocas `.github/workflows/`: acciones fijadas a un SHA, `permissions:` mínimos y nunca `${{ github.event.* }}` dentro de `run:`.
- Lee el resumen del job **Seguridad / Código y dependencias** y explica en el PR cualquier aviso nuevo que venga de tu cambio.
