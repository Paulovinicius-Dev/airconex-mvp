export type Perfil = "admin" | "operador";

export interface Usuario {
  id: string;
  nome: string;
  email: string;
  perfil: Perfil;
  troca_obrigatoria: boolean;
}

export interface Cliente {
  id: string;
  nome: string;
  cpf: string;
  telefone: string;
  endereco_entrega: string;
}

export type StatusCilindro = "disponivel" | "com_cliente" | "em_recarga" | "manutencao";

export interface Cilindro {
  id: string;
  numero_serie: string;
  capacidade_m3: string;
  validade_teste: string;
  status: StatusCilindro;
  disponivel: boolean;
  motivo_indisponivel: string | null;
}

export interface Lote {
  id: string;
  numero_lote: string;
  fabricante: string;
  data_validade: string;
}

export type StatusParcela = "pendente" | "paga" | "cancelada";

export interface Parcela {
  id: string;
  competencia: string;
  vencimento: string;
  valor: string;
  status: StatusParcela;
  data_pagamento: string | null;
  locacao_id: string;
  cliente_nome: string;
  dias_atraso: number;
}

export interface PreviaParcela {
  numero: number;
  competencia: string;
  vencimento: string;
  valor: string;
}

export interface Resumo {
  parcelas_atrasadas: number;
  valor_atrasado: string;
  vencem_na_semana: number;
  cilindros_com_clientes: number;
}
