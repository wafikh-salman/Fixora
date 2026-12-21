import { useEffect, useRef, useState } from 'react';
import { Bell } from 'lucide-react';
import Button from './Button.jsx';
import { CategoryCard, ProfessionalCard, ReviewCard, ServiceCard } from './Cards.jsx';
import Icon from './Icon.jsx';
import ThemeToggle from './ThemeToggle.jsx';
import SectionHeading from './SectionHeading.jsx';
import { bookingSteps, categories, locations, needs, popularServices, professionals, reviews, trustItems } from '../data/homepageDemoData.js';
import { useCustomerAuth } from '../auth/CustomerAuthContext.jsx';
import { useToast } from '../toast/ToastContext.jsx';
import CustomerProfileDisclosure from './CustomerProfileDisclosure.jsx';

export function Header() {
  const [menuOpen, setMenuOpen] = useState(false);
  const { customer, isAuthenticated, isInitializing, logout } = useCustomerAuth();
  const { showInfo } = useToast();
  const mobileMenuButtonRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return undefined;

    function closeMobileNavigationOnEscape(event) {
      if (event.key === 'Escape' && !event.target.closest?.('.profile-disclosure')) {
        setMenuOpen(false);
        mobileMenuButtonRef.current?.focus();
      }
    }

    document.addEventListener('keydown', closeMobileNavigationOnEscape);
    return () => document.removeEventListener('keydown', closeMobileNavigationOnEscape);
  }, [menuOpen]);

  function showNotificationPlaceholder() {
    showInfo('Customer notifications are not available yet.');
  }

  return (
    <>
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <header className="site-header">
      <div className="header-inner container">
        <a className="brand-capsule" href="#home" aria-label="Fixora home"><img src="/assets/fixora-logo-white.png" alt="Fixora" /></a>
        <button className="mobile-menu-button" aria-expanded={menuOpen} aria-controls="primary-navigation" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} onClick={() => setMenuOpen(!menuOpen)} ref={mobileMenuButtonRef}><Icon name={menuOpen ? 'close' : 'menu'} size={22} /></button>
        <nav id="primary-navigation" className={`primary-navigation ${menuOpen ? 'is-open' : ''}`} aria-label="Main navigation">
          <a className="nav-link is-current" href="#home" onClick={() => setMenuOpen(false)}>Home</a>
          <a className="nav-link" href="#services" onClick={() => setMenuOpen(false)}>Services</a>
          <a className="nav-link" href="#professionals" onClick={() => setMenuOpen(false)}>Professionals</a>
          <a className="nav-link" href="#how-it-works" onClick={() => setMenuOpen(false)}>How It Works</a>
          <a className="nav-link" href="#why-fixora" onClick={() => setMenuOpen(false)}>About Us</a>
        </nav>
        <div className={`header-actions ${menuOpen ? 'is-open' : ''} ${!isInitializing && isAuthenticated ? 'is-authenticated' : ''}`}>
          <label className="header-location"><span className="sr-only">Choose demonstration location</span><Icon name="pin" size={16} /><select defaultValue={locations[0]}>{locations.map((location) => <option key={location}>{location}</option>)}</select><Icon name="chevron" size={15} /></label>
          <ThemeToggle />
          {!isInitializing && !isAuthenticated && (
            <>
              <a className="login-link" href="/login">Login</a>
              <a className="button button--primary header-cta" href="#booking">Get Started</a>
            </>
          )}
          {!isInitializing && isAuthenticated && (
            <>
              <button className="bookings-button" type="button" disabled aria-label="My Bookings, coming soon" title="Bookings are not available yet">
                My Bookings <span>Coming soon</span>
              </button>
              <button className="notification-button" type="button" aria-label="Notifications" title="Notifications" onClick={showNotificationPlaceholder}>
                <Bell size={19} strokeWidth={1.8} aria-hidden="true" />
              </button>
              <CustomerProfileDisclosure customer={customer} onLogout={logout} />
            </>
          )}
        </div>
      </div>
    </header>
    </>
  );
}

export function Hero() {
  return (
    <section className="hero container" id="home">
      <div className="hero-copy">
        <span className="eyebrow">YOUR HOME, IN GOOD HANDS</span>
        <h1>Expert home services, <em>right at your doorstep.</em></h1>
        <p className="hero-description">Book trusted professionals for repairs, installations and everyday home maintenance. Compare technicians, explore transparent prices and choose the right expert for your home.</p>
        <div className="hero-actions"><a className="button button--primary" href="#services">Explore Services <Icon name="arrow" /></a><a className="button button--secondary" href="#how-it-works">How It Works</a></div>
        <ul className="hero-trust" aria-label="Fixora benefits"><li><span><Icon name="shield" /></span>Verified<br />Professionals</li><li><span><Icon name="tag" /></span>Transparent Pricing</li><li><span><Icon name="calendar" /></span>Easy Booking</li></ul>
      </div>
      <div className="hero-visual"><img src="/assets/service-ac.jpg" alt="Technician checking an outdoor air conditioner unit" /><div className="hero-callout"><span className="hero-callout__icon"><Icon name="tag" /></span><div><strong>Transparent pricing</strong><p>Know the price before booking.</p></div></div></div>
    </section>
  );
}

export function BookingPanel({ service, setService, selectedLocation, setSelectedLocation, preferredVisit, setPreferredVisit, onFind }) {
  return (
    <section id="booking" className="booking-wrap container" aria-labelledby="booking-heading">
      <div className="booking-panel">
        <div className="booking-heading"><h2 id="booking-heading">What service do you need today?</h2><p>Compare verified technicians &amp; sample starting prices</p></div>
        <form className="booking-fields" onSubmit={(event) => { event.preventDefault(); onFind(); }}>
          <label className="booking-field"><span>Location</span><span className="field-control"><Icon name="pin" /><select value={selectedLocation} onChange={(event) => setSelectedLocation(event.target.value)}>{locations.map((location) => <option key={location}>{location}</option>)}</select><Icon name="chevron" size={15} /></span></label>
          <label className="booking-field"><span>Service</span><span className="field-control"><Icon name="search" /><select value={service} onChange={(event) => setService(event.target.value)} aria-label="Choose a home service"><option value="">Search for a service</option>{categories.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}{popularServices.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}</select><Icon name="chevron" size={15} /></span></label>
          <label className="booking-field booking-field--visit"><span>Preferred visit</span><span className="field-control"><Icon name="calendar" /><select value={preferredVisit} onChange={(event) => setPreferredVisit(event.target.value)}><option>Today</option><option>Tomorrow</option><option>This week</option></select><Icon name="chevron" size={15} /></span></label>
          <Button type="submit" className="booking-submit"><Icon name="search" /> Find Professionals</Button>
        </form>
        <div className="booking-popular"><span>Popular:</span>{['AC servicing', 'Tap repair', 'Electrical inspection', 'Home deep cleaning'].map((name) => <button key={name} onClick={() => setService(name)}>{name}</button>)}</div>
      </div>
    </section>
  );
}

export function QuickCategories({ onCategory }) {
  return <section id="services" className="section section--sage"><div className="container"><SectionHeading title="What can we help you with?" description="Explore services for every corner of your home." action={<a href="#popular-services" className="text-link heading-action">View All Services <Icon name="arrow" /></a>} /><div className="category-grid">{categories.map((item) => <CategoryCard key={item.name} item={item} onSelect={() => onCategory(item.name)} />)}</div></div></section>;
}

export function PopularServices({ setService, onBook }) {
  const [filter, setFilter] = useState('All Services');
  const filters = ['All Services', 'AC Repair', 'Plumbing', 'Electrical', 'Appliance Repair', 'Home Cleaning'];
  const shown = popularServices.filter((item) => filter === 'All Services' || item.category === filter || item.name === filter);
  return <section id="popular-services" className="section"><div className="container"><SectionHeading title="Popular services" description="Get everyday home problems fixed by experienced professionals. (Sample demo prices shown)" action={<a href="#services" className="text-link heading-action">See All Services <Icon name="arrow" /></a>} /><div className="filter-row" role="group" aria-label="Filter demonstration services">{filters.map((name) => <button className={filter === name ? 'filter-chip is-active' : 'filter-chip'} key={name} aria-pressed={filter === name} onClick={() => { setFilter(name); setService(name === 'All Services' ? '' : name); }}>{name}</button>)}</div><div className="service-grid">{shown.map((item) => <ServiceCard key={item.name} item={item} onBook={() => onBook(item.name)} />)}</div></div></section>;
}

export function PromotionalBanner() {
  return <section className="promo-section section section--sage"><div className="container"><div className="promo-banner"><div className="promo-copy"><span className="eyebrow">HOME CARE MARKETPLACE</span><h2>Give your home the care it deserves.</h2><p>From quick repairs to essential maintenance, find the right professional without the hassle.</p><a href="#services" className="button button--light">Explore Home Services <Icon name="arrow" /></a></div><img src="/assets/promo-home.jpg" alt="Bright, well cared-for living room" loading="lazy" /></div></div></section>;
}

export function FeaturedProfessionals({ onChoose }) {
  return <section id="professionals" className="section"><div className="container"><SectionHeading title="Meet professionals you can trust." description="Compare experience, ratings, prices and availability before choosing your technician." action={<span className="text-link heading-action">Explore All Professionals <Icon name="arrow" /></span>} /><div className="professional-grid">{professionals.map((item) => <ProfessionalCard key={item.name} item={item} onChoose={onChoose} />)}</div></div></section>;
}

export function WhyFixora() {
  return <section id="why-fixora" className="section section--sage"><div className="container"><SectionHeading title="Home services, without the uncertainty." description="Built around clarity, personal choice, and upfront estimates from start to finish." /><div className="trust-grid">{trustItems.map(([title, description], index) => <article className="trust-card" key={title}><span className="trust-icon"><Icon name={['shield', 'tag', 'person', 'check'][index]} /></span><h3>{title}</h3><p>{description}</p></article>)}</div></div></section>;
}

export function HowItWorks() {
  const icons = ['tool', 'person', 'arrow', 'check'];
  return <section id="how-it-works" className="section"><div className="container"><SectionHeading title="Booking the right professional is easy." description="You choose the technician. Your booking request is confirmed once your selected technician accepts." /><div className="steps-grid">{bookingSteps.map(([title, description], index) => <article className="step-card" key={title}><div className="step-card__top"><span>0{index + 1}</span><i><Icon name={icons[index]} /></i></div><h3>{title}</h3><p>{description}</p></article>)}</div></div></section>;
}

export function CustomerReviews() {
  const [offset, setOffset] = useState(0);
  const orderedReviews = [...reviews.slice(offset), ...reviews.slice(0, offset)];
  return <section className="section section--sage"><div className="container"><SectionHeading title="Real care. Better experiences." description="Sample homeowner stories from our marketplace demo." action={<div className="review-controls"><Button variant="icon" aria-label="Previous sample reviews" onClick={() => setOffset((offset + reviews.length - 1) % reviews.length)}>←</Button><Button variant="icon" aria-label="Next sample reviews" onClick={() => setOffset((offset + 1) % reviews.length)}>→</Button></div>} /><div className="review-grid">{orderedReviews.map((review) => <ReviewCard key={review.name} review={review} />)}</div></div></section>;
}

export function NeedsDiscovery({ onNeed }) {
  return <section className="section"><div className="container"><SectionHeading title="Not sure what service you need?" description="Start with what's happening at home and we'll point you to the right service." action={<a href="#booking" className="button button--primary">Find the right service</a>} /><div className="needs-grid">{needs.map(([title, description, icon]) => <button key={title} className="need-card" onClick={() => onNeed(title)}><span className="need-icon"><Icon name={icon} /></span><span><strong>{title}</strong><small>{description}</small></span><Icon name="arrow" size={16} /></button>)}</div></div></section>;
}

export function FinalCta() {
  return <section className="final-cta"><div className="container final-cta__inner"><span className="eyebrow">FIXORA MARKETPLACE</span><h2>Your home deserves<br />the right hands.</h2><p>Explore trusted professionals and book the service you need with confidence.</p><a href="#booking" className="button button--light">Find a Professional <Icon name="arrow" /></a></div></section>;
}

export function Footer() {
  return <footer id="footer" className="site-footer"><div className="container"><div className="footer-grid"><div className="footer-about"><a className="footer-logo" href="#home"><img src="/assets/fixora-logo-white.png" alt="Fixora" /></a><h2>Home Services, Made Simple.</h2><p>A transparent home-services marketplace where you compare verified technicians, inspect starting prices, and choose who enters your home.</p><div className="social-links" aria-label="Social links shown in design"><span aria-label="Instagram">◎</span><span aria-label="Share">↗</span><span aria-label="Email">✉</span></div></div><FooterColumn title="Explore" links={[["Home", "#home"], ["All Services", "#services"], ["Professionals", "#professionals"], ["How It Works", "#how-it-works"]]} /><FooterColumn title="For Customers" links={[["My Bookings", null], ["Help Centre", null], ["Contact Us", null], ["FAQs", null]]} /><FooterColumn title="For Professionals" links={[["Become a Technician", null], ["Technician Login", null], ["Technician Registration", null]]} /><FooterColumn title="Legal" links={[["Terms and Conditions", null], ["Privacy Policy", null], ["Cancellation Policy", null]]} /></div><div className="footer-bottom"><span>© 2026 Fixora Home Services Marketplace. All rights reserved.</span><span>Demo marketplace prototype — sample prices and technician profiles for illustration.</span></div></div></footer>;
}

function FooterColumn({ title, links }) {
  return <div className="footer-column"><h3>{title}</h3>{links.map(([label, href]) => href ? <a href={href} key={label}>{label}</a> : <span key={label} aria-disabled="true" title="Not connected in this homepage demo">{label}</span>)}</div>;
}
