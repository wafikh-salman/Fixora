import { useEffect, useRef, useState } from 'react';
import { ChevronDown, LogOut } from 'lucide-react';

function getCustomerName(customer) {
  return customer?.full_name?.trim() || customer?.email || 'Customer';
}

function getCustomerInitials(customer) {
  const name = customer?.full_name?.trim();
  if (name) {
    return name
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0])
      .join('')
      .toUpperCase();
  }

  return customer?.email?.trim()?.[0]?.toUpperCase() || '?';
}

export default function CustomerProfileDisclosure({ customer, onLogout }) {
  const [isOpen, setIsOpen] = useState(false);
  const disclosureRef = useRef(null);
  const triggerRef = useRef(null);
  const customerName = getCustomerName(customer);

  useEffect(() => {
    if (!isOpen) return undefined;

    function closeOnOutsidePointer(event) {
      if (!disclosureRef.current?.contains(event.target)) {
        setIsOpen(false);
      }
    }

    function closeOnEscape(event) {
      if (event.key === 'Escape') {
        setIsOpen(false);
        triggerRef.current?.focus();
      }
    }

    document.addEventListener('pointerdown', closeOnOutsidePointer);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsidePointer);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [isOpen]);

  function handleLogout() {
    setIsOpen(false);
    onLogout();
  }

  return (
    <div className="profile-disclosure" ref={disclosureRef}>
      <button
        className="profile-trigger"
        type="button"
        aria-expanded={isOpen}
        aria-controls="customer-profile-panel"
        aria-label={`${customerName} profile`}
        onClick={() => setIsOpen((wasOpen) => !wasOpen)}
        ref={triggerRef}
      >
        <span className="profile-avatar" aria-hidden="true">{getCustomerInitials(customer)}</span>
        <span className="profile-trigger__name">{customerName}</span>
        <ChevronDown className="profile-trigger__chevron" size={16} aria-hidden="true" />
      </button>

      <div className="profile-panel" id="customer-profile-panel" role="region" aria-label="Customer profile" hidden={!isOpen}>
        <div className="profile-panel__identity">
          <span className="profile-avatar profile-avatar--large" aria-hidden="true">{getCustomerInitials(customer)}</span>
          <div className="profile-panel__details">
            <strong>{customerName}</strong>
            {customer?.email && customer.email !== customerName && <span>{customer.email}</span>}
            {customer?.phone && <span>{customer.phone}</span>}
          </div>
        </div>
        <div className="profile-panel__divider" />
        <button className="profile-logout" type="button" onClick={handleLogout}>
          <LogOut size={17} aria-hidden="true" />
          <span>Log out</span>
        </button>
      </div>
    </div>
  );
}
