const { test, expect } = require('@playwright/test');
const { AdicionarAlarmePage } = require('../pages/AdicionarAlarmePage.cjs');

test('funcional positivo: exibe a orientação ao selecionar Alarme e oculta ao voltar para Notificação', async ({ page }) => {
  const adicionar = new AdicionarAlarmePage(page);
  await adicionar.abrir();
  await expect(adicionar.orientacaoAlarme).toBeHidden();

  await adicionar.selecionarAlarme();

  await expect(adicionar.orientacaoAlarme).toBeVisible();

  await adicionar.selecionarNotificacao();
  await expect(adicionar.orientacaoAlarme).toBeHidden();
});

test('funcional negativo: rejeita o cadastro de um alarme com horário inválido', async ({ page }) => {
  const adicionar = new AdicionarAlarmePage(page);
  const nome = 'Medicamento E2E com horário inválido';
  const horario = '25:00';
  await adicionar.abrir();
  await adicionar.selecionarAlarme();
  await adicionar.preencher({ nome, horario, intervalo: '8', duracao: '2' });

  await adicionar.tentarSalvar();

  await expect(adicionar.formulario).toBeVisible();
  await expect(adicionar.horario).toHaveValue(horario);
  await adicionar.abrirListaDeMedicamentos();
  await expect(adicionar.listaCadastrados).toBeVisible();
  await expect(adicionar.todos).toHaveText('Todos (0)');
  await expect(adicionar.medicamentoCadastrado(nome)).toHaveCount(0);
});

test('não funcional: alcança a opção Alarme pelo teclado com foco visível', async ({ page }) => {
  const adicionar = new AdicionarAlarmePage(page);
  await adicionar.abrir();
  await adicionar.iniciarNavegacaoPelaDosagem();

  await adicionar.avancarFoco();
  await expect(adicionar.notificacao).toBeFocused();

  await adicionar.avancarFoco();
  await expect(adicionar.alarme).toBeFocused();
  await expect(adicionar.alarme).toHaveCSS('outline-style', /^(auto|solid)$/);
  await expect(adicionar.alarme).not.toHaveCSS('outline-width', '0px');
});
