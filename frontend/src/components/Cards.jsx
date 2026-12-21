import Button from './Button.jsx';
import Icon from './Icon.jsx';

export function CategoryCard({ item, onSelect }) {
  return (
    <article className="category-card">
      <button className="card-image-button" onClick={onSelect} aria-label={`Explore ${item.name}`}>
        <img src={item.image} alt={item.alt} loading="lazy" />
      </button>
      <div className="category-card__body">
        <h3>{item.name}</h3><p>{item.description}</p>
        <button className="text-link" onClick={onSelect}>Explore <Icon name="arrow" size={17} /></button>
      </div>
    </article>
  );
}

export function ServiceCard({ item, onBook }) {
  return (
    <article className="service-card">
      <img className="service-card__image" src={item.image} alt="" loading="lazy" />
      <div className="service-card__body">
        <div className="service-card__meta"><span className="demo-rating"><Icon name="star" size={13} /> {item.rating} (Demo)</span><strong>From {item.price}</strong></div>
        <h3>{item.name}</h3><p>{item.description}</p>
        <Button className="service-card__button" onClick={onBook}>Book Now</Button>
      </div>
    </article>
  );
}

export function ProfessionalCard({ item, onChoose }) {
  return (
    <article className="professional-card">
      <div className="professional-card__photo">
        <img src={item.image} alt={`Demonstration portrait of ${item.name}`} loading="lazy" />
        <span className="badge badge--verified"><Icon name="check" size={13} /> Verified (Demo)</span>
        <span className="badge badge--availability">{item.availability}</span>
      </div>
      <div className="professional-card__body">
        <div className="professional-card__title"><div><h3>{item.name}</h3><p>{item.trade}</p></div><strong>{item.price}<small>Starting</small></strong></div>
        <div className="professional-card__stats"><span><b>★ {item.rating}</b> ({item.reviews} demo reviews)</span><span>{item.experience}</span></div>
        <div className="professional-card__actions"><Button variant="secondary" onClick={onChoose}>View Profile</Button><Button onClick={onChoose}>Choose Technician</Button></div>
      </div>
    </article>
  );
}

export function ReviewCard({ review }) {
  return (
    <article className="review-card">
      <div className="review-card__top"><span className="review-stars" aria-label="5 out of 5 demo stars">★★★★★</span><span className="review-category">{review.category}</span></div>
      <blockquote>“{review.quote}”</blockquote>
      <div className="review-card__person">
        {review.image ? <img src={review.image} alt="" loading="lazy" /> : <span className="avatar-fallback" aria-hidden="true">{review.name.charAt(0)}</span>}
        <div><strong>{review.name}</strong><span>{review.date} · Sample Review</span></div>
      </div>
    </article>
  );
}
