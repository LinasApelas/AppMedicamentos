# Playwright no SyncMed

O Playwright inicia o Expo localmente na porta 8091 e abre o SyncMed no Chromium. Os três testes usam o Page Object `AdicionarAlarmePage`. Cada teste começa com um perfil de navegador novo.

| Tipo | Cenário |
| --- | --- |
| Funcional positivo | Exibe a orientação ao selecionar Alarme e a oculta ao voltar para Notificação. |
| Funcional negativo | Rejeita o horário `25:00`, permanece no formulário e não registra o medicamento. |
| Não funcional | Verifica a ordem de foco a partir de Dosagem e o contorno de foco da opção Alarme ao navegar com Tab. |

A partir da raiz do projeto, no PowerShell:

```powershell
npm --prefix front ci
cd front/e2e
npm install
npx playwright install chromium
npm test
npm run report
```

O relatório fica em `front/e2e/playwright-report/index.html`. Abra um teste no relatório e clique em **Trace** ou execute este comando dentro de `front/e2e`:

```powershell
$trace = Get-ChildItem test-results -Recurse -Filter trace.zip | Select-Object -First 1
npx playwright show-trace $trace.FullName
```
