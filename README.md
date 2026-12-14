# Ground Station Booking System

Agenda Flask para três antenas de uma estação fictícia em Aveiro. Funciona localmente com SQLite, sem ligação a equipamento ou a serviços externos. A aplicação regista pedidos de reserva. Não calcula passagens orbitais nem comanda antenas.

## Executar

Com Python 3.10 ou superior e Flask já instalado, executa `python3 app.py` e abre [127.0.0.1:5000](http://127.0.0.1:5000). Para terminar, usa Ctrl+C.

Para instalar num ambiente virtual novo em Linux, corre na pasta do projeto

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 app.py
```

As reservas ficam em `instance/agenda.sqlite`, criado no primeiro arranque e excluído do Git. Após reiniciar o servidor, atualiza os formulários abertos.

## Utilização

1. Indica o satélite, a antena, a data, o início em UTC e a duração em minutos.
2. Carrega em **Criar reserva**. A agenda abre no dia escolhido.
3. Usa as setas para mudar de dia e **Hoje** para voltar ao dia atual em UTC. As barras verdes remetem para os detalhes da reserva.
4. Para libertar um intervalo, escolhe **Cancelar** na lista e confirma.
5. Usa a caixa **Pesquisar** por cima da lista para filtrar as reservas do dia pelo nome do satélite.
6. **Exportar CSV** cria `reservas-AAAA-MM-DD.csv` na pasta `exports/` ao lado da base de dados e descarrega o ficheiro.

Uma reserva pode durar entre 1 e 1440 minutos. Duas reservas da mesma antena podem tocar-se no limite, por exemplo das 09:00 às 09:15 e das 09:15 às 09:30. Não se podem sobrepor. Antenas diferentes podem funcionar em simultâneo. Os marcadores (−1) e (+1) indicam que a reserva começou no dia anterior ou termina no dia seguinte. A agenda permite registos retroativos para simular planos de contacto.

## Testes

```bash
python3 -m unittest -v
```

Os testes usam bases de dados temporárias. Cobrem a persistência, o cancelamento, as regras de sobreposição, dois pedidos concorrentes, a passagem da meia-noite e a validação de dados.

## Âmbito do exercício 5

Versão inicial criada com assistência do Codex. É uma aplicação local de utilizador único, sem contas, JWT ou separação de permissões. Qualquer pessoa com acesso à aplicação pode gerir a agenda. Não a exponhas como serviço público.

O ramo `exercise5-seeded` introduz deliberadamente quatro fraquezas para o exercício 5 (SQL injection, XSS refletido, path traversal e CSRF por GET). O ramo `main` mantém a versão sem fraquezas introduzidas. A lista completa, com localização, PoC e impacto esperado, está em [`docs/SEEDED-WEAKNESSES.md`](docs/SEEDED-WEAKNESSES.md). Os testes funcionais não substituem a documentação dos casos, as análises do exercício nem o registo individual de prompts e decisões.

## Licença

[MIT](LICENSE)
