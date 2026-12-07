class AdicionarAlarmePage {
  constructor(page) {
    this.page = page;
    this.entradaVisitante = page.getByRole('button', { name: 'Continuar sem conta', exact: true });
    this.abaAdicionar = page.getByRole('tab', { name: 'Adicionar', exact: true });
    this.abaLembretes = page.getByRole('tab', { name: 'Lembretes', exact: true });
    this.formulario = page.getByText('Um cuidado de cada vez', { exact: true });
    this.nome = page.getByRole('textbox', { name: 'Medicamento', exact: true });
    this.horario = page.getByRole('textbox', { name: 'Horário da primeira dose', exact: true });
    this.intervalo = page.getByRole('textbox', { name: 'Intervalo em horas', exact: true });
    this.duracao = page.getByRole('textbox', { name: 'Duração em dias', exact: true });
    this.dosagem = page.getByRole('textbox', { name: 'Dosagem (opcional)', exact: true });
    this.alarme = page.getByRole('radio').filter({ hasText: /^Alarme/ });
    this.notificacao = page.getByRole('radio').filter({ hasText: /^Notificação/ });
    this.orientacaoAlarme = page.getByText(/^Com o aplicativo aberto, você verá a tela de alarme/);
    this.salvar = page.getByRole('button', { name: 'Salvar', exact: true });
    this.todos = page.getByRole('tab', { name: /^Todos \(\d+\)$/ });
    this.listaCadastrados = page.getByText('Medicamentos cadastrados', { exact: true });
  }

  async abrir() {
    await this.page.goto('/', { waitUntil: 'domcontentloaded' });
    await this.entradaVisitante.click();
    await this.abaAdicionar.click();
    await this.formulario.waitFor();
  }

  async selecionarAlarme() {
    await this.alarme.click();
  }

  async selecionarNotificacao() {
    await this.notificacao.click();
  }

  async iniciarNavegacaoPelaDosagem() {
    await this.dosagem.focus();
  }

  async avancarFoco() {
    await this.page.keyboard.press('Tab');
  }

  async preencher({ nome, horario, intervalo, duracao }) {
    await this.nome.fill(nome);
    await this.horario.fill(horario);
    await this.intervalo.fill(intervalo);
    await this.duracao.fill(duracao);
  }

  async tentarSalvar() {
    await this.salvar.click();
  }

  async abrirListaDeMedicamentos() {
    await this.abaLembretes.click();
    await this.todos.click();
  }

  medicamentoCadastrado(nome) {
    return this.page.getByText(nome, { exact: true });
  }
}

module.exports = { AdicionarAlarmePage };
