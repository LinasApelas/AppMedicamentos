# Deploy de teste gratuito: Neon, Render e APK

Este roteiro publica a API Spring Boot no Render, usa PostgreSQL gerenciado no Neon
e gera um APK instalável com Expo EAS. É para testes com dados fictícios, não para
armazenar dados reais de saúde.

## 1. Neon

O projeto `syncmed-teste` já está ligado à branch `production`, e o backend local já
usa o role `syncmed_app` através de `back/BackEndAlarme/.env.app.local`. Não copie a
URL do banco para o app nem para arquivos versionados.

O plano gratuito pode suspender o compute ao atingir os limites. Confira os limites
atuais no painel do Neon.

## 2. Render

1. Conecte o repositório GitHub ao Render e crie um Blueprint usando `render.yaml`.
2. No formulário inicial, preencha as três variáveis secretas usando os valores
   correspondentes em `back/BackEndAlarme/.env.app.local`:

   - `SPRING_DATASOURCE_URL`
   - `SPRING_DATASOURCE_USERNAME`
   - `SPRING_DATASOURCE_PASSWORD`

O Blueprint define `SYNCMED_SESSION_COOKIE_SECURE=true` e
`SPRING_JPA_SHOW_SQL=false`.

O Blueprint já marca as três credenciais do banco como `sync: false`, para que não
sejam gravadas no Git. O serviço usa o Dockerfile do backend e o plano Free.

O serviço lê `PORT` automaticamente; o Render fornece essa variável. Após o deploy,
copie a URL pública HTTPS do serviço. O plano gratuito pode dormir após inatividade,
então a primeira chamada pode demorar para acordar a API.

O arquivo local `back/BackEndAlarme/.env.app.local` contém as variáveis Spring JDBC
do role `syncmed_app`. Use esses três valores (`SPRING_DATASOURCE_URL`,
`SPRING_DATASOURCE_USERNAME` e `SPRING_DATASOURCE_PASSWORD`) no painel do Render;
não use a URL do role proprietário. `syncmed_app` tem leitura/escrita no banco
`neondb` e permissão `CREATE` apenas no schema `public`, necessária para o Hibernate
criar/atualizar as tabelas da aplicação.

## 3. APK Android

O perfil `preview` em `front/eas.json` já gera APK para instalação direta. No PowerShell:

```powershell
cd front
$env:EXPO_PUBLIC_API_URL = 'https://SUA-API.onrender.com'
npx eas-cli@latest login
npx eas-cli@latest build -p android --profile preview
```

Baixe o APK pelo link fornecido pelo EAS e instale no celular. A URL é pública e fica
embutida no APK; nunca coloque senhas ou chaves privadas em `EXPO_PUBLIC_*`.

## Segurança e estado do banco

- O Spring Boot usa `ddl-auto=update` nesta aplicação. Para este primeiro teste, use
  um banco Neon descartável e confira o esquema após a inicialização.
- Use contas e medicamentos fictícios. O plano gratuito não deve ser tratado como
  backup ou armazenamento confiável.
- Gere uma senha nova para o banco. Não reutilize senhas que já apareceram em arquivos
  de configuração ou histórico do repositório.
- O Render Free dorme após 15 minutos sem tráfego e pode levar aproximadamente um
  minuto para responder à primeira requisição seguinte.
