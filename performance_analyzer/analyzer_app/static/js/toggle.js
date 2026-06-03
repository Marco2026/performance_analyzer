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
  
  function updateToggleState(checkbox, toggleSwitch) {
    if (checkbox.checked) {
      toggleSwitch.classList.add('active');
    } else {
      toggleSwitch.classList.remove('active');
    }
  }
});
