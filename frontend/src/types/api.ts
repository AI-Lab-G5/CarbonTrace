export const FONTES_APROVADAS = ['eletricidade', 'diesel', 'gasolina', 'glp'] as const;
export type FonteAprovada = typeof FONTES_APROVADAS[number];
export interface Autoria {
  criado_por_uid?: string | null;
  criado_em?: string | null;
  atualizado_por_uid?: string | null;
  atualizado_em?: string | null;
}
export interface Unidade extends Autoria {
  id: string;
  nome: string;
  cidade: string;
  uf: string;
  codigo?: string | null;
  ativa?: boolean;
  fontes_esperadas?: FonteAprovada[];
}
export interface Pagina<T> { itens: T[]; total_na_pagina: number; limite: number; proximo_cursor: string | null }
export interface Fator { fonte_id: string; nome: string; unidades_aceitas: string[]; unidade_base: string; kg_co2e_por_unidade: string; teto_mensal: string; fonte_referencia: string; status: string }
export interface Versao { versao: string; fatores: Fator[]; vigencia_inicio: string; status: string }
export interface Consumo extends Autoria { id: string; unidade_id: string; competencia: string; fonte_id: string; quantidade_informada: string; unidade_informada: string; quantidade_convertida: string; unidade_base: string; fator_versao: string; fator_valor: string; emissao_kg_co2e: string; escopo: string; status: "ativo" | "cancelado"; revisao_atual: number }

export interface Revisao extends Pick<Consumo, 'quantidade_informada' | 'unidade_informada' | 'quantidade_convertida' | 'unidade_base' | 'fator_versao' | 'fator_valor' | 'emissao_kg_co2e' | 'escopo' | 'status'> {
  revisao: number;
  tipo: 'criacao' | 'correcao' | 'cancelamento';
  motivo: string | null;
  registrado_por_uid: string;
  registrado_em: string;
}

export interface SnapshotSummary {
  id: string;
  competencia: string;
  versao: number;
  gerado_em: string;
  gerado_por_uid: string;
  impressao_digital: string;
  unidades_no_total: number;
  total_kg_co2e: string;
}
export interface Snapshot extends SnapshotSummary {
  empresa_nome: string | null;
  versoes_de_fator: string[];
  tem_fator_preliminar: boolean;
  unidades_pendentes?: number | null;
  regioes_disponiveis?: string[] | null;
  por_regiao: { regiao: string; emissao_kg_co2e: string; unidades: number }[];
  por_escopo: { escopo: string; emissao_kg_co2e: string }[];
}
export interface SnapshotUnit {
  unidade_id: string;
  unidade_nome: string;
  codigo: string | null;
  pendencias: string[];
  parcial: boolean;
  coleta_completa: boolean;
  regiao: string;
  emissao_kg_co2e: string;
  fontes_lancadas: number;
  unidade_ativa: boolean;
  posicao: number | null;
  fontes_esperadas?: string[] | null;
  fontes_faltantes?: string[] | null;
}
export interface SnapshotComparison {
  competencia: string;
  snapshot_id: string;
  disponivel: boolean;
  motivo: string | null;
  mediana_kg_co2e: string;
  elegiveis: number;
  linhas: { unidade_id: string; codigo: string | null; unidade_nome: string; emissao_kg_co2e: string; desvio_percentual: string; alerta: boolean }[];
}
