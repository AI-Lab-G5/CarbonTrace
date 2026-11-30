export interface SnapshotSummary {
  id: string;
  competencia: string;
  versao: number;
  gerado_em: string;
  total_kg_co2e: string;
}
export interface Snapshot extends SnapshotSummary {
  por_regiao: { regiao: string; emissao_kg_co2e: string }[];
  por_escopo: { escopo: string; emissao_kg_co2e: string }[];
}
export interface SnapshotUnit {
  unidade_id: string;
  unidade_nome: string;
  regiao: string;
  emissao_kg_co2e: string;
  fontes_lancadas: number;
  unidade_ativa: boolean;
  posicao: number;
}
export interface SnapshotComparison {
  disponivel: boolean;
  motivo: string | null;
  mediana_kg_co2e: string;
  elegiveis: number;
  linhas: { unidade_id: string; desvio_percentual: string; alerta: boolean }[];
}
