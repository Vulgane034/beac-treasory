import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import App, { createQueryClient } from "../App";
import { runSimulation } from "../services/simulation";
import { situation, startServer } from "./server";

let server: ReturnType<typeof startServer>;

beforeEach(() => {
  server = startServer();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

function open(path: string, profile?: "Analyste" | "Responsable" | "Auditeur") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App client={createQueryClient()} />
    </MemoryRouter>,
  );
  if (!profile) return;
  fireEvent.click(screen.getByLabelText(new RegExp(profile)));
  fireEvent.click(screen.getByRole("button", { name: "Entrer" }));
}

const setAmount = (value: number) =>
  fireEvent.change(screen.getByRole("slider"), { target: { value } });

test("sans profil, toute adresse mène à l'entrée", () => {
  open("/placements");
  expect(screen.getByRole("heading", { name: "Entrer dans la démonstration" })).toBeTruthy();
  expect(server.requests).toHaveLength(0);
});

test("la projection affiche la position, le verdict et la mention fictive", async () => {
  open("/projection", "Analyste");
  expect(await screen.findByText("10,0 Md FCFA")).toBeTruthy();
  expect(screen.getByText(/8,0 Md mobilisables, 6,5 Md de besoins nets à 30 jours/)).toBeTruthy();
  expect(await screen.findByText("✓ Tenable")).toBeTruthy();
  expect(screen.getByText(/jusqu'à 4,8 % de moins/)).toBeTruthy();
  expect(screen.getByText("27,2 M FCFA")).toBeTruthy();
  expect(screen.getByText("Données fictives")).toBeTruthy();
});

test("le verdict ne décrit jamais un autre montant que celui affiché", async () => {
  open("/projection", "Analyste");
  await screen.findByText("✓ Tenable");
  setAmount(3e9);
  expect(screen.queryByText("✓ Tenable")).toBeNull();
  expect(screen.getByText("Calcul en cours…")).toBeTruthy();
  expect(await screen.findByText("! Trop risqué")).toBeTruthy();
  expect(screen.getByText(/Point bas de -102 M FCFA à J\+25/)).toBeTruthy();
});

test("un montant supérieur au mobilisable est bloqué, sans fiche possible", async () => {
  open("/projection", "Analyste");
  await screen.findByText("✓ Tenable");
  setAmount(9e9);
  expect(await screen.findByText("✕ Bloqué")).toBeTruthy();
  const button = screen.getByRole("button", { name: "Créer la fiche de décision" });
  expect((button as HTMLButtonElement).disabled).toBe(true);
});

test("créer une fiche l'ouvre avec ses scénarios, ses hypothèses et sa résistance", async () => {
  open("/projection", "Analyste");
  await screen.findByText("✓ Tenable");
  fireEvent.click(screen.getByRole("button", { name: "Créer la fiche de décision" }));
  expect(
    await screen.findByRole("heading", { name: /Placer 2,0\sMd en BTA 13 semaines/ }),
  ).toBeTruthy();
  const compared = screen.getByRole("table", { name: "Scénarios comparés" });
  expect(within(compared).getAllByRole("row")).toHaveLength(3);
  const stress = screen.getByRole("table", { name: "Si les clients versent moins" });
  expect(within(stress).getByText("489 M")).toBeTruthy();
  fireEvent.click(screen.getByRole("tab", { name: "Hypothèses et sources" }));
  expect(screen.getByRole("heading", { name: "À valider par la Trésorerie" })).toBeTruthy();
  expect(screen.getByText(/52 flux/)).toBeTruthy();
});

test("une fiche perdue par le serveur est expliquée", async () => {
  open("/fiches/FD-PERDUE", "Analyste");
  expect(await screen.findByText("Cette fiche n'existe plus")).toBeTruthy();
});

test("les conditions modifiées partent à l'API, les conditions invalides non", async () => {
  open("/placements", "Analyste");
  const rate = await screen.findByLabelText("Taux annuel (%)");
  fireEvent.change(rate, { target: { value: "6,25" } });
  await waitFor(() =>
    expect(
      server.requests.some((r) => r.scenario?.proposed_investments?.[0]?.rate_pct === "6.25"),
    ).toBe(true),
  );
  const before = server.requests.length;
  fireEvent.change(rate, { target: { value: "-1" } });
  expect(screen.getByText("Nombre positif, ex. 5,5")).toBeTruthy();
  expect(screen.getByText("Corrigez les conditions du titre.")).toBeTruthy();
  await new Promise((resolve) => setTimeout(resolve, 300));
  const sent = server.requests.slice(before).flatMap((r) => r.scenario?.proposed_investments ?? []);
  expect(sent.every((item) => item.rate_pct !== "-1")).toBe(true);
});

test("l'auditeur consulte sans jamais simuler", async () => {
  open("/projection", "Auditeur");
  await screen.findByText(/consulte la projection sans simuler/);
  await new Promise((resolve) => setTimeout(resolve, 300));
  expect(server.requests.map((r) => r.path)).toEqual(["/treasury/group", "/treasury/situation"]);
  expect(server.requests[0].role).toBe("auditor");
});

test("passer auditeur efface les résultats de la simulation", async () => {
  open("/projection", "Analyste");
  await screen.findByText("27,2 M FCFA");
  fireEvent.click(screen.getByRole("button", { name: /Analyste/ }));
  fireEvent.click(screen.getByRole("button", { name: "Auditeur" }));
  await screen.findByText(/consulte la projection sans simuler/);
  expect(screen.queryByText("27,2 M FCFA")).toBeNull();
  expect(screen.queryByText(/Avec 2,0 Md placés/)).toBeNull();
});

test("un serveur arrêté est annoncé, et l'écran repart quand il revient", async () => {
  server.down = true;
  const client = createQueryClient();
  client.setDefaultOptions({ queries: { retry: false } });
  render(
    <MemoryRouter initialEntries={["/projection"]}>
      <App client={client} />
    </MemoryRouter>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Entrer" }));
  expect(await screen.findByText(/Le serveur ne répond pas/)).toBeTruthy();
  server.down = false;
  fireEvent.click(screen.getByRole("button", { name: "Réessayer" }));
  expect(await screen.findByText("10,0 Md FCFA")).toBeTruthy();
});

test("une fiche remplacée entre-temps n'est jamais associée au mauvais calcul", async () => {
  const get = server.latest.get.bind(server.latest);
  let first = true;
  server.latest.get = (id) => {
    const brief = get(id);
    if (!first || !brief) return brief;
    first = false;
    return { ...brief, generated_at: "2000-01-01T00:00:00Z" };
  };
  const placement = {
    instrument_id: "BTA-DEMO-13S",
    instrument_type: "BTA" as const,
    amount: "2000000000",
    rate_pct: "5.5",
    tenor_days: 91,
    fee_bps: "5",
  };
  const { result, brief } = await runSimulation("analyst", situation, "X", placement);
  expect(brief?.generated_at).toBe(result.generated_at);
  expect(server.requests.filter((r) => r.path === "/scenarios/simulate")).toHaveLength(2);
});

test("l'accueil montre le groupe, les banques à surveiller et ce qui manque", async () => {
  open("/", "Analyste");
  expect(await screen.findByText("48,5 Md")).toBeTruthy();
  const row = screen.getByRole("row", { name: /Banque C/ });
  expect(within(row).getByText("✕ Dessous")).toBeTruthy();
  expect(within(row).getByText("-1,3 Md")).toBeTruthy();
  const watch = screen.getByRole("heading", { name: "À surveiller" }).parentElement!;
  expect(within(watch).getAllByRole("button")).toHaveLength(2);
  expect(screen.queryByText(/Total incomplet/)).toBeNull();
});

test("une banque sans position rend le total visiblement incomplet", async () => {
  server.missing = [
    { entity_id: "BQ-E", entity_name: "Banque E", country: "X", is_synthetic: true },
  ];
  open("/", "Analyste");
  expect(await screen.findByText(/Total incomplet : aucune position pour Banque E/)).toBeTruthy();
});

test("ouvrir une banque simule bien pour elle, et garde son montant en y revenant", async () => {
  open("/", "Analyste");
  await screen.findByText("48,5 Md");
  fireEvent.click(within(screen.getByRole("table")).getByRole("button", { name: "Banque C" }));
  await screen.findByText("✓ Tenable");
  expect(server.requests.filter((r) => r.scenario).every((r) => r.entity === "BQ-C")).toBe(true);
  setAmount(3e9);
  await screen.findByText("! Trop risqué");

  const scope = () => screen.getByLabelText("Périmètre") as HTMLSelectElement;
  fireEvent.change(scope(), { target: { value: "BQ-B" } });
  await screen.findByText("✓ Tenable");
  expect(server.requests[server.requests.length - 1].entity ?? "BQ-B").toBe("BQ-B");
  fireEvent.change(scope(), { target: { value: "BQ-C" } });
  expect(await screen.findByText("! Trop risqué")).toBeTruthy();
});

test("les échéances se filtrent par banque et par jour", async () => {
  open("/echeances", "Auditeur");
  expect(await screen.findByRole("heading", { name: "Plus grosses sorties" })).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Périmètre"), { target: { value: "BQ-C" } });
  fireEvent.click(
    within(await screen.findByRole("table")).getByRole("button", { name: /21 janv/ }),
  );
  expect(screen.getByRole("heading", { name: "Le 21 janvier" })).toBeTruthy();
  expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    expect.stringMatching(/Dette interbancaire, Banque C-2,1.Md/),
  ]);
});

test.each([
  ["/filiales", /Banque C : il manque/],
  ["/flux", /D'où vient l'argent/],
  ["/resistance", /Et si les clients versent moins que prévu/],
  ["/donnees", /D'où viennent les chiffres affichés/],
])("la page %s s'affiche pour l'auditeur", async (path, text) => {
  open(path, "Auditeur");
  expect(await screen.findByText(text)).toBeTruthy();
});

test("la courbe des taux affiche les chiffres publiés, leur date et leurs sources", async () => {
  open("/courbe", "Auditeur");
  const gabon = await screen.findByRole("row", { name: /Gabon/ });
  expect(
    within(gabon)
      .getAllByRole("cell")
      .map((cell) => cell.textContent),
  ).toEqual(["5,89", "9,26", "10,15", "8,60", "7,15"]);
  expect(screen.getByText(/Gabon -2,1 pt, courbe inversée/)).toBeTruthy();
  expect(screen.getByText(/Dernières courbes trouvées : juillet 2026/)).toBeTruthy();
  const source = screen.getByRole("link", { name: /titres publics gabonais, juillet 2026/ });
  expect(source.getAttribute("href")).toMatch(/^https:\/\/www\.beac\.int\//);
});

test("les données réelles et fictives ne portent jamais la même mention", async () => {
  open("/courbe", "Auditeur");
  expect(await screen.findByText("Données publiques réelles")).toBeTruthy();
  expect(screen.queryByText("Données fictives")).toBeNull();
  fireEvent.click(screen.getByRole("link", { name: "Contreparties" }));
  expect(await screen.findByText("Données fictives")).toBeTruthy();
  expect(screen.queryByText("Données publiques réelles")).toBeNull();
});

test("une adjudication sans résultat publié n'est pas montrée comme un échec", async () => {
  open("/adjudications", "Auditeur");
  expect(await screen.findByText(/3 émissions sur 9/)).toBeTruthy();
  const unpublished = screen.getByRole("row", { name: /25 nov/ });
  expect(within(unpublished).getAllByText("n. p.")).toHaveLength(2);
  fireEvent.change(screen.getByLabelText("État"), { target: { value: "Cameroun" } });
  expect(screen.queryByRole("row", { name: /25 nov/ })).toBeNull();
  expect(screen.getByText(/1 émission sur 2/)).toBeTruthy();
});

test("le marché secondaire distingue le cumul et ce qui s'est ajouté", async () => {
  open("/secondaire", "Auditeur");
  expect(await screen.findByText(/dont 2.665,3.Md depuis le 31 juillet/)).toBeTruthy();
  expect(screen.getByText(/Qui a émis : 11.016,7.Md/)).toBeTruthy();
});

test("les contreparties se jugent sur les fonds propres de chaque banque", async () => {
  open("/contreparties", "Auditeur");
  expect(
    await screen.findByText(/Entreprise 2, BTP dépasse la limite de la Banque C de 250.M/),
  ).toBeTruthy();
  expect(screen.getAllByRole("row")).toHaveLength(13);
  // Un État n'est ni conforme ni en dépassement : le texte ne tranche pas.
  expect(
    within(screen.getByRole("row", { name: /État du Congo/ })).getByText("À confirmer"),
  ).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Périmètre"), { target: { value: "BQ-B" } });
  expect(screen.getByText(/Aucun client au-dessus de la limite/)).toBeTruthy();
  // Proche pour la Banque A, respectée pour la Banque B.
  expect(
    within(screen.getByRole("row", { name: /Entreprise 1/ })).getByText(/Respectée/),
  ).toBeTruthy();
});

test("les créances suivent les classes COBAC et chiffrent la provision manquante", async () => {
  open("/creances", "Auditeur");
  expect(await screen.findByText(/15,1.Md de crédits sont en souffrance/)).toBeTruthy();
  expect(screen.getByText(/Banque C : il manque 150.M de provisions/)).toBeTruthy();
  expect(screen.getByText("Banque D passerait sous le seuil de trésorerie.")).toBeTruthy();
});

test("les normes montrent ce qui manque, le texte et les points à confirmer", async () => {
  open("/normes", "Auditeur");
  const liquidity = await screen.findByRole("row", { name: /Liquidité à un mois/ });
  expect(within(liquidity).getByText(/✕ 89,2/)).toBeTruthy();
  expect(within(liquidity).getByText(/manque 960.M/)).toBeTruthy();
  expect(screen.getByRole("tab", { name: "Calcul de la liquidité, Banque C" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Banque A" }));
  expect(screen.getByRole("tab", { name: "Calcul de la liquidité, Banque A" })).toBeTruthy();
  fireEvent.click(screen.getByRole("tab", { name: "5 points à confirmer" }));
  expect(screen.getByText(/Rien trouvé pour 2026/)).toBeTruthy();
});
