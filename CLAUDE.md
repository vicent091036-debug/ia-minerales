# Claude · ia-minerales

- **Seguridad en todo lo que se programe:** antes de dar por bueno cualquier PR (también los de Codex) usa la skill `revisar-seguridad-pr`; para apps Android y webs, `auditar-app-android-web`; para lo demás, `ciberseguridad` (pack Anthropic-Cybersecurity-Skills fijado a 54a7988). El workflow `.github/workflows/seguridad.yml` corre Gitleaks (bloquea) y Semgrep + npm audit (informan) en cada PR. Todo en la nube, nunca en el PC.
