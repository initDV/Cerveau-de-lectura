# Référence Lectura (non vendored)

Les fichiers source et fixtures de Lectura ne sont pas copiés dans ce dépôt. La référence sélectionnée est `initDV/Lectura` au commit `e563bbbdea5553ec62842a0e1a7b214bffeb1fd4` (branche `arena/d2229c4f-lectura` au moment de l’audit). Pour recréer localement le checkout :

```sh
git clone https://github.com/initDV/Lectura.git /tmp/lectura-planificateur
git -C /tmp/lectura-planificateur checkout --detach e563bbbdea5553ec62842a0e1a7b214bffeb1fd4
make eval LECTURA_REFERENCE_DIR=/tmp/lectura-planificateur
```

Le runner refuse tout autre commit. Le workflow CI utilise également ce SHA complet. La référence est en lecture seule ; ce dépôt ne modifie pas Lectura.
