/**
 * INSS Predictor - Versão JavaScript para n8n
 * Este script processa arquivos CNIS, Receita e Explicações para normalizar dados e prever restituição.
 */

const TETO_INSS_ANUAL = {
    2019: 5839.45,
    2020: 6101.06,
    2021: 6433.57,
    2022: 7087.22,
    2023: 7507.49,
    2024: 7786.02,
};

const CATEGORIA_EMPREGADO = [1, 101, 102, 103, 104, 105, 106, 107];
const CATEGORIA_CI_11 = [711, 712, 721, 722, 731, 734, 738];
const CATEGORIA_CI_20 = [723, 741, 751, 761, 771, 781];

class INSSPredictor {
    constructor() {
        this.warnings = [];
    }

    /**
     * Retorna o teto do INSS para uma competência (MM/YYYY ou YYYY-MM)
     */
    getTeto(competencia) {
        if (!competencia) return TETO_INSS_ANUAL[2024];
        const ano = parseInt(competencia.includes('-') ? competencia.split('-')[0] : competencia.split('/')[1]);
        return TETO_INSS_ANUAL[ano] || TETO_INSS_ANUAL[2024];
    }

    /**
     * Normaliza competência para YYYY-MM
     */
    normalizeComp(v) {
        if (!v) return v;
        v = v.trim();
        if (v.includes('/')) {
            const [p1, p2] = v.split('/');
            return p1.length === 2 ? `${p2}-${p1}` : `${p1}-${p2}`;
        }
        return v;
    }

    /**
     * Limpa valores monetários de string para float
     */
    parseMoeda(v) {
        if (v === null || v === undefined) return 0;
        if (typeof v === 'number') return v;
        const s = v.toString().trim().replace(/\./g, '').replace(',', '.');
        return parseFloat(s) || 0;
    }

    /**
     * Extrai dados do CNIS JSON
     */
    parseCNIS(cnisJson) {
        const result = { pessoa: null, contribuicoes: [], periodo: {}, fontes: [] };
        if (!cnisJson || !cnisJson.paginas) return result;

        cnisJson.paginas.forEach(pg => {
            // Dados da Pessoa
            if (!result.pessoa && pg.dados_extraidos) {
                result.pessoa = {
                    nome: pg.dados_extraidos.Nome?.split('\n')[0],
                    cpf: pg.dados_extraidos.CPF?.replace(/[^\d]/g, ''),
                    nit: pg.dados_extraidos.NIT,
                };
            }

            // Contribuições
            if (pg.contribuicoes) {
                pg.contribuicoes.forEach(c => {
                    const comp = this.normalizeComp(c.competencia);
                    const teto = this.getTeto(comp);
                    result.contribuicoes.push({
                        competencia: comp,
                        remuneracao: c.remuneracao,
                        teto_vigente: teto,
                        acima_teto: c.remuneracao > teto
                    });
                });
            }
        });
        return result;
    }

    /**
     * Extrai dados da Receita JSON
     */
    parseReceita(receitaJson) {
        const result = { total_restituir: 0, contribuicoes: [] };
        if (!receitaJson) return result;

        const info = receitaJson.informacoes_prestadas || {};
        const tabela = info.tabela_contribuicoes || {};
        
        // Extrai Total (do cabeçalho)
        if (tabela.cabecalhos) {
            tabela.cabecalhos.forEach(cab => {
                cab.forEach((item, i) => {
                    if (item && item.toString().toUpperCase().includes('RESTITUIR')) {
                        const valor = this.parseMoeda(cab[i + 1]);
                        if (valor > 0) result.total_restituir = valor;
                    }
                });
            });
        }

        // Extrai Linhas
        if (tabela.linhas_dados) {
            tabela.linhas_dados.forEach(linha => {
                if (linha[0] && linha[0].match(/\d{2}\/\d{4}/)) {
                    result.contribuicoes.push({
                        competencia: this.normalizeComp(linha[0]),
                        remuneracao: this.parseMoeda(linha[10]), // Total contribuição
                        diferenca: this.parseMoeda(linha[13])
                    });
                }
            });
        }
        return result;
    }

    /**
     * Extrai do Texto de Explicações
     */
    parseExplicacoes(texto) {
        const codes = [];
        if (!texto) return codes;
        const t = texto.toUpperCase();

        if (t.includes('ACIMA DO TETO')) codes.push('CONTRIB_ACIMA_TETO');
        if (t.includes('CONTRIBUINTE INDIVIDUAL')) codes.push('CI');
        if (t.includes('EMPREGADO')) codes.push('EMPREGADO');
        if (t.includes('FPAS 639')) codes.push('FPAS_639');
        
        return codes;
    }

    /**
     * Calcula o valor estimado (Baseline)
     */
    prever(caseData) {
        let estimativa = 0;
        // Lógica: 11% sobre o que exceder o teto no CNIS
        caseData.contribuicoes_cnis.forEach(c => {
            if (c.acima_teto) {
                const excesso = c.remuneracao - c.teto_vigente;
                estimativa += excesso * 0.11;
            }
        });
        return estimativa;
    }

    /**
     * Executa pipeline completa para um caso
     */
    processarCaso(cnis, receita, explicacoes) {
        const cnisData = this.parseCNIS(cnis);
        const receitaData = this.parseReceita(receita);
        const reason_codes = this.parseExplicacoes(explicacoes);

        const normalized = {
            case_id: cnisData.pessoa?.nome || 'desconhecido',
            pessoa: cnisData.pessoa,
            contribuicoes_cnis: cnisData.contribuicoes,
            total_restituir_receita: receitaData.total_restituir,
            reason_codes: reason_codes,
            total_restituir_estimado: 0
        };

        normalized.total_restituir_estimado = this.prever(normalized);
        
        return normalized;
    }
}

// Exportação para n8n ou Node.js
if (typeof module !== 'undefined') {
    module.exports = INSSPredictor;
}

// Exemplo de uso no n8n:
/*
const predictor = new INSSPredictor();
const result = predictor.processarCaso(
    $input.item.json.cnis, 
    $input.item.json.receita, 
    $input.item.json.explicacoes
);
return result;
*/
