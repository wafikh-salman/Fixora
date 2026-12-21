export default function SectionHeading({ title, description, action, tone = 'default' }) {
  return (
    <div className={`section-heading section-heading--${tone}`}>
      <div>
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}
