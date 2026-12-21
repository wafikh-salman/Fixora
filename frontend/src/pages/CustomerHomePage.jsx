import { useState } from 'react';
import { BookingPanel, CustomerReviews, FeaturedProfessionals, FinalCta, Footer, Header, Hero, HowItWorks, NeedsDiscovery, PopularServices, PromotionalBanner, QuickCategories, WhyFixora } from '../components/HomepageSections.jsx';

export default function CustomerHomePage() {
  const [service, setService] = useState('');
  const [selectedLocation, setSelectedLocation] = useState('Bengaluru — Indiranagar');
  const [preferredVisit, setPreferredVisit] = useState('Today');
  const scrollTo = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });

  function chooseCategory(category) {
    setService(category);
    scrollTo('booking');
  }

  function chooseService(name) {
    setService(name);
    scrollTo('booking');
  }

  function chooseProfessional() {
    // This UI-only control returns to the search panel; it does not select or book a demo technician.
    scrollTo('booking');
  }

  function chooseNeed(title) {
    const needService = title.includes('AC') ? 'AC Repair' : title.includes('leaking') ? 'Plumbing' : title.includes('Electrical') ? 'Electrical' : title.includes('Appliance') ? 'Appliance Repair' : title.includes('cleaning') ? 'Home Cleaning' : 'Carpentry';
    chooseCategory(needService);
  }

  return (
    <>
      <Header />
      <main id="main-content" tabIndex="-1">
        <div className="hero-area"><Hero /><BookingPanel service={service} setService={setService} selectedLocation={selectedLocation} setSelectedLocation={setSelectedLocation} preferredVisit={preferredVisit} setPreferredVisit={setPreferredVisit} onFind={() => scrollTo('popular-services')} /></div>
        <QuickCategories onCategory={chooseCategory} />
        <PopularServices setService={setService} onBook={chooseService} />
        <PromotionalBanner />
        <FeaturedProfessionals onChoose={chooseProfessional} />
        <WhyFixora />
        <HowItWorks />
        <CustomerReviews />
        <NeedsDiscovery onNeed={chooseNeed} />
        <FinalCta />
      </main>
      <Footer />
    </>
  );
}
