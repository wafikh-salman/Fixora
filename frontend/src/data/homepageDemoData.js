// Demonstration content only. Replace this module with approved API-backed data later.
export const locations = ['Bengaluru — Indiranagar', 'Bengaluru — Koramangala', 'Bengaluru — Whitefield'];

export const categories = [
  { name: 'AC Repair', description: 'Servicing, cooling checks, and split or window unit installation.', image: '/assets/service-ac.jpg', alt: 'Technician checking an air conditioner unit' },
  { name: 'Plumbing', description: 'Leak fixes, tap replacements, drain clearing, and bathroom fittings.', image: '/assets/service-plumbing.jpg', alt: 'Hand checking a bathroom faucet' },
  { name: 'Electrical', description: 'Switchboards, ceiling fan mounting, lighting, and safety checks.', image: '/assets/service-electrical.jpg', alt: 'Technician working on electrical wiring' },
  { name: 'Appliance Repair', description: 'Washing machines, refrigerators, microwaves, and kitchen appliances.', image: '/assets/service-appliance.jpg', alt: 'Technician repairing a household appliance' },
  { name: 'Carpentry', description: 'Door locks, cabinet hinges, shelving, and custom furniture fixes.', image: '/assets/service-carpentry.jpg', alt: 'Carpenter working on a household repair' },
  { name: 'Home Cleaning', description: 'Full-home deep cleaning, kitchen degreasing, and bathroom sanitization.', image: '/assets/service-cleaning.jpg', alt: 'Professional cleaning a bright living room' },
];

export const popularServices = [
  { name: 'AC servicing', category: 'AC Repair', price: '₹499', rating: '4.9', description: 'Jet-pump filter wash, coil cleaning, and airflow inspection.', image: '/assets/service-ac.jpg' },
  { name: 'AC installation', category: 'AC Repair', price: '₹1,299', rating: '4.8', description: 'Indoor & outdoor unit mounting, piping, and vacuum test.', image: '/assets/service-ac.jpg' },
  { name: 'Tap repair', category: 'Plumbing', price: '₹299', rating: '4.9', description: 'Fix dripping faucets, replace cartridges, or install mixers.', image: '/assets/service-plumbing.jpg' },
  { name: 'Bathroom plumbing', category: 'Plumbing', price: '₹399', rating: '4.8', description: 'Showerheads, flush tanks, angle valves, and drain clearing.', image: '/assets/service-plumbing.jpg' },
  { name: 'Electrical inspection', category: 'Electrical', price: '₹349', rating: '4.9', description: 'MCB checks, switchboard diagnostics, and earthing safety test.', image: '/assets/service-electrical.jpg' },
  { name: 'Washing machine repair', category: 'Appliance Repair', price: '₹449', rating: '4.8', description: 'Front & top-load drainage, spin, and motor troubleshooting.', image: '/assets/service-appliance.jpg' },
  { name: 'Fan installation', category: 'Electrical', price: '₹249', rating: '4.9', description: 'Ceiling, exhaust, or wall-mounted fan fitting and regulator setup.', image: '/assets/service-electrical.jpg' },
  { name: 'Home deep cleaning', category: 'Home Cleaning', price: '₹1,499', rating: '4.9', description: 'Room-by-room dusting, scrubbing, kitchen & bath sanitization.', image: '/assets/service-cleaning.jpg' },
];

export const professionals = [
  { name: 'Rashid K.', trade: 'AC & Appliance Specialist', price: '₹499', rating: '4.9', reviews: 128, experience: '6+ years exp.', image: '/assets/pro-rashid.jpg', availability: 'Available today (Demo)' },
  { name: 'Nikhil S.', trade: 'Plumbing & Electrical', price: '₹399', rating: '4.8', reviews: 96, experience: '5+ years exp.', image: '/assets/pro-nikhil.jpg', availability: 'Next slot 2 PM (Demo)' },
  { name: 'Jason P.', trade: 'Home Repair & Carpentry', price: '₹599', rating: '4.9', reviews: 73, experience: '7+ years exp.', image: '/assets/pro-jason.jpg', availability: 'Available tomorrow (Demo)' },
];

export const trustItems = [
  ['Verified Professionals', "Explore technicians who have completed Fixora's verification process."],
  ['Transparent Pricing', 'View service prices before sending a booking request.'],
  ['Your Choice Matters', 'Compare professionals and choose the technician you prefer.'],
  ['Clear Estimates', 'Review additional repair estimates and approve the work before it begins.'],
];

export const bookingSteps = [
  ['Find a Service', 'Choose the home service you need.'],
  ['Compare Professionals', 'Explore technicians, experience, ratings and prices.'],
  ['Send Your Booking Request', 'Select your preferred technician, appointment slot and address.'],
  ['Get Your Service Done', 'Once your technician accepts, get your home service completed.'],
];

export const reviews = [
  { category: 'AC Servicing', quote: 'Being able to compare technician profiles and see the starting price upfront made all the difference. Rashid arrived on time and explained every step.', name: 'Ananya M.', date: '14 Nov 2026', image: '' },
  { category: 'Plumbing', quote: 'Nikhil fixed our leaking kitchen mixer and checked the bathroom pressure valve too. He shared a clear estimate before replacing the part.', name: 'Rohan D.', date: '02 Dec 2026', image: '' },
  { category: 'Carpentry', quote: 'Clean work and zero guesswork. I picked Jason after reading his carpentry reviews, and he aligned three wardrobe doors in under an hour.', name: 'Meera K.', date: '06 Dec 2026', image: '' },
];

export const needs = [
  ['Something is leaking.', 'Explore tap repair, pipe joints, and bathroom plumbing.', 'drop'],
  ['My AC is not cooling.', 'Book AC servicing, filter wash, or cooling diagnostics.', 'snow'],
  ['Electrical problem.', 'Schedule an electrical inspection, switch, or fan fitting.', 'bolt'],
  ['Appliance stopped working.', 'Compare technicians for washing machine & fridge repairs.', 'tool'],
  ['Need home cleaning.', 'Book full-home deep cleaning, kitchen, or bathroom care.', 'home'],
  ['Furniture needs repair.', 'Hinges, locks, doors, and shelving handled by carpenters.', 'tool'],
];
