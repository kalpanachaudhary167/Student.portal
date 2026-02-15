document.querySelectorAll('.alert').forEach(alert=>{
    setTimeout(()=>{new bootstrap.Alert(alert).close()},5000);
});
console.log('Student Portal loaded');
