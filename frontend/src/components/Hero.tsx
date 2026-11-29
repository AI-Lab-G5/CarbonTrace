import { Link } from 'react-router';
import { CarbonTopography } from '@/components/CarbonTopography';

export interface HeroProps {
  authorized?: boolean;
}

const monitoredSources = [
  { name: 'Eletricidade', unit: 'kWh', scope: 'Escopo 2' },
  { name: 'Diesel', unit: 'L', scope: 'Escopo 1' },
  { name: 'Gasolina', unit: 'L', scope: 'Escopo 1' },
  { name: 'GLP', unit: 'kg', scope: 'Escopo 1' },
] as const;

export function Hero({ authorized = false }: HeroProps) {
  return (
    <section className="landing-hero" aria-labelledby="home-title">
      <CarbonTopography />

      <div className="wrap hero-shell">
        <div className="hero-monolith">
          <h1 id="home-title" className="hero-wordmark">
            <span className="hero-wordmark-carbon">Carbon</span>
            <span className="hero-wordmark-trace">Trace</span>
          </h1>
        </div>

        <div className="hero-rule" aria-hidden="true" />

        <div className="hero-editorial-grid">
          <div className="hero-statement">
            <p className="hero-lead">
              Inventário de emissões em CO<sub className="chem-sub">2</sub>e para redes de varejo e franquias.
            </p>
            <p className="hero-description">
              Organize suas lojas, registre consumos mensais por fonte e acompanhe
              a memória de cálculo com fatores versionados.
            </p>
          </div>

          <div className="hero-actions-column">
            <div className="hero-actions">
              <Link
                className="hero-primary-btn"
                to={authorized ? '/unidades' : '/entrar'}
              >
                {authorized ? 'Abrir meu painel' : 'Acessar plataforma'}
              </Link>
              <Link className="hero-secondary-link" to="/#como-funciona">
                Ver como funciona
              </Link>
            </div>
            {!authorized && (
              <p className="hero-access-note">
                Acesso às lojas mediante convite da sua empresa.
              </p>
            )}
          </div>
        </div>

        <div className="hero-baseline" aria-labelledby="hero-sources-heading">
          <p id="hero-sources-heading" className="hero-sources-label">
            Fontes contempladas
          </p>
          <ul className="hero-source-index">
            {monitoredSources.map(source => (
              <li key={source.name} className="hero-source-item">
                <span className="hero-source-name">{source.name}</span>
                <span className="hero-source-meta">
                  {source.unit} · {source.scope}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
