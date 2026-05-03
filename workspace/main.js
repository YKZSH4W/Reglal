// TODO: revisar nombres y seguridad
var total = 0;
function foo(usuario) {
    console.log("debug");
    if (usuario == null) {
        eval("total = total + 1");
    }
    return total;
}
