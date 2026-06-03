document.addEventListener('DOMContentLoaded', function() {
  const checkboxes = document.querySelectorAll('input[type="checkbox"][id*="sort_alphabetically"]');
  
  checkboxes.forEach(checkbox => {
    const wrapper = checkbox.closest('.sort-toggle-wrapper');
    if (!wrapper) return;
    
    const toggleSwitch = wrapper.querySelector('.sort-toggle-switch');
    if (!toggleSwitch) return;
    
    // Actualizar estado inicial
    updateToggleState(checkbox, toggleSwitch);
    
    // Escuchar cambios
    checkbox.addEventListener('change', function() {
      updateToggleState(checkbox, toggleSwitch);
    });
    
    // Permitir hacer clic en el label para cambiar el estado
    toggleSwitch.addEventListener('click', function(e) {
      e.preventDefault();
      checkbox.checked = !checkbox.checked;
      checkbox.dispatchEvent(new Event('change', { bubbles: true }));
      updateToggleState(checkbox, toggleSwitch);
    });
  });

  const accordionButtons = document.querySelectorAll('[data-accordion-toggle]');

  accordionButtons.forEach(button => {
    const panelId = button.getAttribute('aria-controls');
    const panel = panelId ? document.getElementById(panelId) : null;
    const icon = button.querySelector('[data-accordion-icon]');

    if (!panel) return;

    const setExpanded = expanded => {
      button.setAttribute('aria-expanded', expanded ? 'true' : 'false');
      panel.classList.toggle('hidden', !expanded);
      if (icon) {
        icon.classList.toggle('rotate-180', expanded);
      }
    };

    setExpanded(button.getAttribute('aria-expanded') === 'true');

    button.addEventListener('click', function() {
      const expanded = button.getAttribute('aria-expanded') === 'true';
      setExpanded(!expanded);
    });
  });
  
  function updateToggleState(checkbox, toggleSwitch) {
    if (checkbox.checked) {
      toggleSwitch.classList.add('active');
    } else {
      toggleSwitch.classList.remove('active');
    }
  }
});
