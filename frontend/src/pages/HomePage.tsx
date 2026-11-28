import { Link } from 'react-router';
import { Hero } from '@/components/Hero';
import { Reveal } from '@/components/Reveal';
import { TeamCard } from '@/components/TeamCard';
import { team } from '@/data/team';

const features = [
  { number: '01', title: 'Suas unidades, organizadas.', text: 'Reúna as lojas da sua empresa em um espaço de trabalho e mantenha a coleta conectada a cada unidade.', icon: 'units' },
  { number: '02', title: 'Consumos que contam uma história.', text: 'Registre eletricidade, diesel, gasolina e GLP por mês, com quantidades e unidades de medida compatíveis.', icon: 'energy' },
  { number: '03', title: 'Emissões com uma origem clara.', text: 'Consulte a estimativa em CO₂e e acompanhe a quantidade, a conversão e a versão do fator de cada cálculo.', icon: 'trace' },
] as const;

function FeatureIcon({ kind }: { kind: (typeof features)[number]['icon'] }) {
  return <svg viewBox="0 0 32 32" width="30" height="30" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {kind === 'units' ? <><path d="M5 28V8l11-4 11 4v20M3 28h26M13 28v-7h6v7"/><path d="M10 11h2m8 0h2m-12 5h2m8 0h2"/></> : kind === 'energy' ? <path d="m18 3-12 16h9l-1 10 12-17h-9l1-9Z"/> : <><circle cx="7" cy="23" r="4"/><circle cx="25" cy="9" r="4"/><path d="M11 23h9a5 5 0 0 0 0-10h-8a5 5 0 0 1 0-10h5M7 19v-4m18 0v3"/></>}
  </svg>;
}

export function HomePage({ authorized = false }: { authorized?: boolean }) {
  return <div className="landing-page">
    <Hero authorized={authorized} />

    <section id="sobre" className="wrap landing-section about-section" tabIndex={-1} aria-labelledby="about-title">
      <Reveal><div className="about-grid"><div><h2 id="about-title">Cuidar do amanhã<br/>começa por <span>entender o hoje.</span></h2></div><div className="about-copy"><p>O CarbonTrace é um projeto de tecnologia em desenvolvimento para ajudar redes de varejo e franquias a organizar seus consumos e compreender as emissões de gases de efeito estufa associadas às suas operações.</p><p>Da energia que mantém uma loja funcionando aos combustíveis usados no dia a dia, cada registro ajuda a construir uma visão mais clara do impacto da empresa.</p><div className="about-principle"><p>Dados mais claros.<br/><strong>Escolhas mais conscientes.</strong></p></div></div></div></Reveal>
    </section>

    <section id="como-funciona" className="wrap landing-section how-section" tabIndex={-1} aria-labelledby="how-title">
      <Reveal><div className="landing-section-heading"><div><h2 id="how-title">Um caminho simples.<br/><span>Uma visão mais clara.</span></h2></div><p>Organize, registre e entenda.<br/>Acompanhe a origem de cada resultado.</p></div></Reveal>
      <div className="feature-grid">{features.map(feature => <Reveal key={feature.number}><article className="landing-feature"><div className="feature-top"><FeatureIcon kind={feature.icon}/><span>{feature.number}</span></div><h3>{feature.title}</h3><p>{feature.text}</p></article></Reveal>)}</div>
      <p className="method-note">As estimativas consideram as fontes previstas e os fatores disponíveis para cada período. Fatores preliminares não representam um inventário homologado.</p>
    </section>

    <section id="equipe" className="landing-section team-section" tabIndex={-1} aria-labelledby="team-title"><div className="wrap">
      <Reveal><div className="landing-section-heading"><div><h2 id="team-title">Quem constrói o <span>CarbonTrace.</span></h2></div><p>Equipe de produto, engenharia e qualidade da Universidade de Brasília (AI Lab UnB).</p></div></Reveal>
      <Reveal><ul className="team-grid">{team.map(member => <TeamCard key={member.login} member={member}/>)}</ul></Reveal>
    </div></section>

    <section className="wrap landing-section access-section" aria-labelledby="access-title"><Reveal><div className="access-panel"><div className="access-copy"><h2 id="access-title">{authorized ? <>Continue o inventário<br/>das suas <span>unidades.</span></> : <>Acesse o painel<br/>da sua <span>empresa.</span></>}</h2><p>{authorized ? 'Retome a coleta mensal e consulte a memória de cálculo das emissões registradas.' : 'Organize suas lojas, registre consumos de energia e combustíveis e consulte estimativas em CO₂e com fatores versionados.'}</p></div><div className="access-actions-block"><Link className="hero-primary-btn access-primary-btn" to={authorized ? '/unidades' : '/entrar'}>{authorized ? 'Abrir meu painel' : 'Entrar na conta'}</Link>{!authorized && <><Link className="access-signup" to="/entrar?modo=cadastro">Primeiro acesso? <strong>Criar conta</strong></Link><p className="access-invite">O acesso às lojas depende de convite da sua empresa.</p></>}</div></div></Reveal></section>
  </div>;
}
