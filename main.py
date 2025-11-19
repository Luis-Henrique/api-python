from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

app = FastAPI(
    title="OpenAPI definition",
    version="v0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================
# Pydantic Models (Schemas)
# ==========================

class PromptDto(BaseModel):
    titulo: str
    descricao: str


class Prompt(PromptDto):
    id: int


class UsuarioDto(BaseModel):
    nome: str
    email: Optional[str] = None
    senha: str
    profissao: str


class Usuario(UsuarioDto):
    id: int = Field(..., description="ID do usuário")


class IA(BaseModel):
    id: Optional[int] = None
    nome: str
    descricao: str
    tipo: Optional[str] = None
    ecoScore: Optional[int] = None
    # Mantemos o campo (pra bater com o schema original),
    # mas NÃO vamos popular pra evitar ciclo
    avaliacoes: List["Avaliacao"] = Field(default_factory=list)


class Avaliacao(BaseModel):
    id: Optional[int] = None
    nota: int = Field(..., ge=1, le=5)
    comentario: Optional[str] = None
    data: datetime
    usuario: Usuario
    ia: IA


class TarefaDto(BaseModel):
    titulo: str
    descricao: str
    dificuldade: Optional[str] = None
    tempoDisponivel: Optional[int] = None
    usuarioId: Optional[int] = None


class Recomendacao(BaseModel):
    id: Optional[int] = None
    conteudoGerado: Optional[str] = None
    insights: Optional[str] = None
    passos: Optional[str] = None
    dataGeracao: datetime
    usuario: Usuario
    ia: Optional[IA] = None


class Tarefa(BaseModel):
    id: int
    titulo: str
    descricao: str
    dificuldade: Optional[str] = None
    tempoDisponivel: Optional[int] = None
    dataCriacao: datetime
    usuario: Usuario
    recomendacao: Optional[Recomendacao] = None


class AvaliacaoDto(BaseModel):
    nota: Optional[int] = None
    comentario: Optional[str] = None
    usuarioId: Optional[int] = None
    iaId: Optional[int] = None


class Alerta(BaseModel):
    id: Optional[int] = None
    mensagem: str
    prioridade: str
    data: datetime
    usuario: Usuario


# --- MODELOS DE PUSH TOKEN ---

class TokenIn(BaseModel):
    token: str
    platform: Optional[str] = None
    userId: Optional[str] = None
    deviceId: Optional[str] = None


class TokenOut(TokenIn):
    id: str = Field(default_factory=lambda: uuid4().hex)


# Resolver forward refs
IA.update_forward_refs()
Avaliacao.update_forward_refs()


# ==========================
# "Banco" em memória
# ==========================

usuarios: Dict[int, Usuario] = {}
ias: Dict[int, IA] = {}
tarefas: Dict[int, Tarefa] = {}
recomendacoes: Dict[int, Recomendacao] = {}
avaliacoes: Dict[int, Avaliacao] = {}
alertas: Dict[int, Alerta] = {}
alertas_por_usuario: Dict[int, List[Alerta]] = {}
TOKENS: List[TokenOut] = []

usuario_id_seq = 1
ia_id_seq = 1
tarefa_id_seq = 1
recomendacao_id_seq = 1
avaliacao_id_seq = 1
alerta_id_seq = 1

prompts: Dict[int, Prompt] = {}
prompt_id_seq = 1


# Helpers
def get_usuario_or_404(user_id: int) -> Usuario:
    user = usuarios.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    return user


def get_ia_or_404(ia_id: int) -> IA:
    ia = ias.get(ia_id)
    if not ia:
        raise HTTPException(status_code=404, detail="IA não encontrada")
    return ia


def get_tarefa_or_404(tarefa_id: int) -> Tarefa:
    tarefa = tarefas.get(tarefa_id)
    if not tarefa:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    return tarefa


def get_recomendacao_or_404(recomendacao_id: int) -> Recomendacao:
    rec = recomendacoes.get(recomendacao_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Recomendação não encontrada")
    return rec


def get_avaliacao_or_404(avaliacao_id: int) -> Avaliacao:
    av = avaliacoes.get(avaliacao_id)
    if not av:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada")
    return av


# ==========================
# /usuarios
# ==========================

@app.get(
    "/usuarios",
    response_model=List[Usuario],
    tags=["usuario-controller"],
    summary="listar",
)
def listar_usuarios():
    return list(usuarios.values())


@app.post(
    "/usuarios",
    response_model=Usuario,
    tags=["usuario-controller"],
    summary="criar",
)
def criar_usuario(body: UsuarioDto):
    global usuario_id_seq
    new_user = Usuario(id=usuario_id_seq, **body.dict())
    usuarios[usuario_id_seq] = new_user
    usuario_id_seq += 1
    return new_user


@app.get(
    "/usuarios/{id}",
    response_model=Usuario,
    tags=["usuario-controller"],
    summary="buscar",
)
def buscar_usuario(id: int):
    return get_usuario_or_404(id)


@app.put(
    "/usuarios/{id}",
    response_model=Usuario,
    tags=["usuario-controller"],
    summary="atualizar",
)
def atualizar_usuario(id: int, body: UsuarioDto):
    user = get_usuario_or_404(id)
    updated = user.copy(update=body.dict())
    usuarios[id] = updated
    return updated


@app.delete(
    "/usuarios/{id}",
    tags=["usuario-controller"],
    summary="deletar",
)
def deletar_usuario(id: int):
    if id in usuarios:
        del usuarios[id]
    return Response(status_code=200)


# ==========================
# /ia
# ==========================

@app.get(
    "/ia",
    response_model=List[IA],
    tags=["ia-controller"],
    summary="listar_1",
)
def listar_ia():
    return list(ias.values())


@app.post(
    "/ia",
    response_model=IA,
    tags=["ia-controller"],
    summary="criar_2",
)
def criar_ia(body: IA):
    global ia_id_seq
    new_ia = IA(
        id=ia_id_seq,
        nome=body.nome,
        descricao=body.descricao,
        tipo=body.tipo,
        ecoScore=body.ecoScore,
        avaliacoes=[],  # sempre vazio pra evitar ciclo
    )
    ias[ia_id_seq] = new_ia
    ia_id_seq += 1
    return new_ia


@app.get(
    "/ia/{id}",
    response_model=IA,
    tags=["ia-controller"],
    summary="buscar_3",
)
def buscar_ia(id: int):
    return get_ia_or_404(id)


@app.put(
    "/ia/{id}",
    response_model=IA,
    tags=["ia-controller"],
    summary="atualizar_1",
)
def atualizar_ia(id: int, body: IA):
    ia_obj = get_ia_or_404(id)
    updated = IA(
        id=id,
        nome=body.nome,
        descricao=body.descricao,
        tipo=body.tipo,
        ecoScore=body.ecoScore,
        avaliacoes=ia_obj.avaliacoes,  # continua vazio
    )
    ias[id] = updated
    return updated


@app.delete(
    "/ia/{id}",
    tags=["ia-controller"],
    summary="deletar_1",
)
def deletar_ia(id: int):
    if id in ias:
        del ias[id]
    return Response(status_code=200)


# ==========================
# /tarefas
# ==========================

@app.post(
    "/tarefas",
    response_model=Tarefa,
    tags=["tarefa-controller"],
    summary="criar_1",
)
def criar_tarefa(body: TarefaDto):
    global tarefa_id_seq
    if body.usuarioId is None:
        raise HTTPException(status_code=400, detail="usuarioId é obrigatório")
    usuario = get_usuario_or_404(body.usuarioId)
    new_tarefa = Tarefa(
        id=tarefa_id_seq,
        titulo=body.titulo,
        descricao=body.descricao,
        dificuldade=body.dificuldade,
        tempoDisponivel=body.tempoDisponivel,
        dataCriacao=datetime.utcnow(),
        usuario=usuario,
        recomendacao=None,
    )
    tarefas[tarefa_id_seq] = new_tarefa
    tarefa_id_seq += 1
    return new_tarefa


@app.get(
    "/tarefas/{id}",
    response_model=Tarefa,
    tags=["tarefa-controller"],
    summary="buscar_1",
)
def buscar_tarefa(id: int):
    return get_tarefa_or_404(id)


# ==========================
# /recomendacoes
# ==========================

@app.post(
    "/recomendacoes/gerar/{tarefaId}",
    response_model=Recomendacao,
    tags=["recomendacao-controller"],
    summary="gerar",
)
def gerar_recomendacao(tarefaId: int):
    global recomendacao_id_seq
    tarefa = get_tarefa_or_404(tarefaId)

    ia_escolhida: Optional[IA] = next(iter(ias.values()), None)

    conteudo = f"Plano gerado para a tarefa '{tarefa.titulo}'."
    insights = "Priorize passos curtos, use pausas e revise o que foi aprendido."
    passos = "1) Ler material\n2) Praticar exercícios\n3) Revisar pontos difíceis"

    recomendacao = Recomendacao(
        id=recomendacao_id_seq,
        conteudoGerado=conteudo,
        insights=insights,
        passos=passos,
        dataGeracao=datetime.utcnow(),
        usuario=tarefa.usuario,
        ia=ia_escolhida,
    )

    recomendacoes[recomendacao_id_seq] = recomendacao
    recomendacao_id_seq += 1

    tarefa_atualizada = tarefa.copy(update={"recomendacao": recomendacao})
    tarefas[tarefa.id] = tarefa_atualizada

    return recomendacao


@app.get(
    "/recomendacoes/{id}",
    response_model=Recomendacao,
    tags=["recomendacao-controller"],
    summary="buscar_2",
)
def buscar_recomendacao(id: int):
    return get_recomendacao_or_404(id)


# ==========================
# /avaliacoes
# ==========================

@app.post(
    "/avaliacoes",
    response_model=Avaliacao,
    tags=["avaliacao-controller"],
    summary="criar_3",
)
def criar_avaliacao(body: AvaliacaoDto):
    global avaliacao_id_seq

    if body.usuarioId is None or body.iaId is None or body.nota is None:
        raise HTTPException(status_code=400, detail="usuarioId, iaId e nota são obrigatórios")

    usuario = get_usuario_or_404(body.usuarioId)
    ia_obj = get_ia_or_404(body.iaId)

    avaliacao = Avaliacao(
        id=avaliacao_id_seq,
        nota=body.nota,
        comentario=body.comentario,
        data=datetime.utcnow(),
        usuario=usuario,
        ia=ia_obj,
    )
    avaliacoes[avaliacao_id_seq] = avaliacao
    avaliacao_id_seq += 1

    # ⚠️ NÃO adicionamos em ia_obj.avaliacoes pra evitar ciclo
    # ia_obj.avaliacoes.append(avaliacao)

    return avaliacao


@app.get(
    "/avaliacoes/{id}",
    response_model=Avaliacao,
    tags=["avaliacao-controller"],
    summary="buscar_4",
)
def buscar_avaliacao(id: int):
    return get_avaliacao_or_404(id)


# ==========================
# /alertas
# ==========================

@app.post(
    "/alertas/{usuarioId}",
    response_model=Alerta,
    tags=["alerta-controller"],
    summary="criar_4",
)
def criar_alerta(
    usuarioId: int,
    mensagem: str = Query(...),
    prioridade: str = Query(...),
):
    global alerta_id_seq
    usuario = get_usuario_or_404(usuarioId)

    alerta = Alerta(
        id=alerta_id_seq,
        mensagem=mensagem,
        prioridade=prioridade,
        data=datetime.utcnow(),
        usuario=usuario,
    )
    alertas[alerta_id_seq] = alerta

    if usuarioId not in alertas_por_usuario:
        alertas_por_usuario[usuarioId] = []
    alertas_por_usuario[usuarioId].append(alerta)

    alerta_id_seq += 1
    return alerta


@app.get(
    "/alertas/usuario/{usuarioId}",
    response_model=List[Alerta],
    tags=["alerta-controller"],
    summary="listarPorUsuario",
)
def listar_alertas_por_usuario(usuarioId: int):
    get_usuario_or_404(usuarioId)
    return alertas_por_usuario.get(usuarioId, [])


# ==========================
# /push-tokens
# ==========================

@app.get("/push-tokens", response_model=List[TokenOut])
def list_push_tokens():
    return TOKENS


@app.post("/push-tokens", response_model=TokenOut, status_code=201)
def register_push_token(t: TokenIn):
    if not t.token or len(t.token) < 10:
        raise HTTPException(status_code=400, detail="Token inválido")

    for i, item in enumerate(TOKENS):
        if (
            item.token == t.token
            or (t.userId and item.userId == t.userId)
            or (t.deviceId and item.deviceId == t.deviceId)
        ):
            updated = TokenOut(id=item.id, **t.dict())
            TOKENS[i] = updated
            return updated

    out = TokenOut(**t.dict())
    TOKENS.insert(0, out)
    return out


@app.delete("/push-tokens/{token_id}")
def delete_push_token(token_id: str):
    global TOKENS
    before = len(TOKENS)
    TOKENS = [x for x in TOKENS if x.id != token_id]
    if len(TOKENS) == before:
        raise HTTPException(status_code=404, detail="Token não encontrado")
    return {"ok": True}


# ==========================
# Root / Health
# ==========================

@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def root():
    return {
        "message": "Mock da API IA Learning em FastAPI. Acesse /docs para o Swagger.",
        "endpoints_extras": ["/push-tokens", "/health"],
    }


@app.get(
    "/prompts",
    response_model=List[Prompt],
    tags=["prompt-controller"],
    summary="listar_prompts",
)
def listar_prompts():
    return list(prompts.values())


@app.post(
    "/prompts",
    response_model=Prompt,
    tags=["prompt-controller"],
    summary="criar_prompt",
)
def criar_prompt(body: PromptDto):
    global prompt_id_seq
    new_prompt = Prompt(
        id=prompt_id_seq,
        titulo=body.titulo,
        descricao=body.descricao,
    )
    prompts[prompt_id_seq] = new_prompt
    prompt_id_seq += 1
    return new_prompt


@app.get(
    "/prompts/{id}",
    response_model=Prompt,
    tags=["prompt-controller"],
    summary="buscar_prompt",
)
def buscar_prompt(id: int):
    prompt = prompts.get(id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt não encontrado")
    return prompt


@app.put(
    "/prompts/{id}",
    response_model=Prompt,
    tags=["prompt-controller"],
    summary="atualizar_prompt",
)
def atualizar_prompt(id: int, body: PromptDto):
    prompt = prompts.get(id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt não encontrado")
    updated = Prompt(
        id=id,
        titulo=body.titulo,
        descricao=body.descricao,
    )
    prompts[id] = updated
    return updated


@app.delete(
    "/prompts/{id}",
    tags=["prompt-controller"],
    summary="deletar_prompt",
)
def deletar_prompt(id: int):
    if id not in prompts:
        raise HTTPException(status_code=404, detail="Prompt não encontrado")
    del prompts[id]
    return Response(status_code=200)

@app.get(
    "/tarefas",
    response_model=List[Tarefa],
    tags=["tarefa-controller"],
    summary="listar_tarefas",
)
def listar_tarefas():
    return list(tarefas.values())


@app.get(
    "/tarefas/{tarefaId}/recomendacao",
    response_model=Recomendacao,
    tags=["recomendacao-controller"],
    summary="buscarPorTarefa",
)
def buscar_recomendacao_por_tarefa(tarefaId: int):
    tarefa = get_tarefa_or_404(tarefaId)
    if not tarefa.recomendacao:
        raise HTTPException(status_code=404, detail="Tarefa ainda não possui recomendação")
    return tarefa.recomendacao

def seed_data():
    """
    Popula o banco em memória com dados iniciais.
    Roda uma vez no startup (se ainda não tiver usuários).
    """
    global usuario_id_seq, ia_id_seq, avaliacao_id_seq

    # Se já tiver usuário, assumimos que já foi seedado
    if usuarios:
        return

    # ==== USUÁRIOS ====
    u1 = criar_usuario(UsuarioDto(
        nome="Luis Cardoso",
        email="luis@example.com",
        senha="123456",
        profissao="Estudante",
    ))
    u2 = criar_usuario(UsuarioDto(
        nome="Ana Silva",
        email="ana@example.com",
        senha="123456",
        profissao="Desenvolvedora",
    ))
    u3 = criar_usuario(UsuarioDto(
        nome="João Santos",
        email="joao@example.com",
        senha="123456",
        profissao="Professor",
    ))

    # ==== IAS ====
    ia1 = criar_ia(IA(
        nome="IA Estudos Geral",
        descricao="Modelo versátil para resumos, explicações e revisão de conteúdos.",
        tipo="chat",
        ecoScore=8,
    ))
    ia2 = criar_ia(IA(
        nome="IA Textos Longos",
        descricao="Ideal para analisar artigos grandes, TCCs e documentos acadêmicos.",
        tipo="chat",
        ecoScore=9,
    ))
    ia3 = criar_ia(IA(
        nome="IA Código Assistente",
        descricao="Auxilia em programação, refatoração e criação de testes automatizados.",
        tipo="code",
        ecoScore=8,
    ))
    ia4 = criar_ia(IA(
        nome="IA Geração de Imagens",
        descricao="Gera imagens criativas para apresentações, thumbnails e protótipos.",
        tipo="image",
        ecoScore=7,
    ))
    ia5 = criar_ia(IA(
        nome="IA Áudio Transcrição",
        descricao="Transcreve reuniões, aulas e podcasts com boa precisão.",
        tipo="audio",
        ecoScore=7,
    ))
    ia6 = criar_ia(IA(
        nome="IA Assistente de Fluxos",
        descricao="Orquestra várias ferramentas de IA para montar planos de estudo completos.",
        tipo="assistant",
        ecoScore=8,
    ))

    # ==== AVALIAÇÕES ====
    criar_avaliacao(AvaliacaoDto(
        nota=5,
        comentario="Excelente para resumos rápidos.",
        usuarioId=u1.id,
        iaId=ia1.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=4,
        comentario="Refatora bem código legado.",
        usuarioId=u1.id,
        iaId=ia3.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=3,
        comentario="Bom, mas às vezes sugere soluções simples demais.",
        usuarioId=u2.id,
        iaId=ia3.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=4,
        comentario="Imagens criativas para slides.",
        usuarioId=u1.id,
        iaId=ia4.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=3,
        comentario="Funciona bem para thumbnails básicas.",
        usuarioId=u3.id,
        iaId=ia4.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=4,
        comentario="Transcrição boa de aulas longas.",
        usuarioId=u2.id,
        iaId=ia5.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=5,
        comentario="Ajuda muito a organizar planos de estudo completos.",
        usuarioId=u1.id,
        iaId=ia6.id,
    ))

    criar_avaliacao(AvaliacaoDto(
        nota=4,
        comentario="Bom para combinar várias ferramentas.",
        usuarioId=u3.id,
        iaId=ia6.id,
    ))

    print("Seed de dados IA Learning aplicado com sucesso.")


@app.on_event("startup")
def on_startup():
    seed_data()
