#include <iostream>
using namespace std;

int main() {
    char name[20];
    gets(name);
    int* value = new int(5);
    goto salida;
salida:
    cout << name << endl;
    delete value;
    return 0;
}
