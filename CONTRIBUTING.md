# 🤝 Como contribuir com o Tico

Que bom que você quer ajudar! Qualquer contribuição conta: ideias, desenhos, relatos de bugs, documentação e código.

## Preparando o ambiente

```bash
git clone https://github.com/JorgeLucas2003/Tico-Amigo-Virtual.git
cd Tico-Amigo-Virtual
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Antes de abrir um Pull Request

```bash
ruff format .        # formata o código
ruff check .         # procura problemas
pytest               # roda os testes
```

A checagem automática (GitHub Actions) roda esses mesmos comandos em todo PR.

## Onde mexer

- **Comportamento e personalidade** → `src/tico/brain.py`. É Python puro, sem interface: toda mudança aqui deve vir com um teste em `tests/test_brain.py`.
- **Lembretes e ausência** → as regras ficam em `src/tico/companion.py` e as frases em `EVENT_PHRASES`, no `brain.py`. Testes em `tests/test_companion.py`.
- **Aparência** → `src/tico/sprite.py`.
- **Janela, mouse e menu** → `src/tico/window.py`.
- **Nova IA compatível com OpenAI** → só adicionar uma entrada em `PRESETS` no `src/tico/providers.py`.
- **Conversa com IA** → `src/tico/chat.py` (prompt de personalidade, emoções). Os testes usam um cliente falso: ninguém precisa de chave de API para contribuir.

## Boas práticas

- Um PR por assunto, pequeno e com uma descrição do que muda.
- Nomes de commits claros, por exemplo: `feat: Tico come queijo`, `fix: Tico sai da tela no monitor 2`.
- Código e comentários podem ser em português.
- Privacidade em primeiro lugar: nada de enviar dados do usuário para fora sem ele saber e permitir.
