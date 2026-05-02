public class Example {
    public String name;

    public static void main(String[] args) {
        System.out.println("debug");
        String a = "hola";
        if (a == "hola") {
            System.out.println("comparacion incorrecta");
        }
        try {
            int x = 1 / 0;
        } catch (Exception e) {}
    }
}
